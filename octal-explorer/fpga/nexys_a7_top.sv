// Nexys A7-100T top level for the folded Officers core.
//
// USB-UART (2 Mbaud, 8N1), little-endian.  Commands from the host:
//   'I'                      -> 'I' fold:u8 mhz:u16 depth:u32 slots:u16
//   'L' n:u32 n x u16        load G(n0-n .. n0-1); the last two go through full
//                            periods (ld_slow) so the pipeline is primed  -> 'l'
//   'S' n:u32                compute n values and stream each as u16       -> ... 's' err:u8
//   'C' n:u32                compute n values at full speed                -> 'c' crc:u32
//                            cycles:u64 last:u16 err:u8 max:u16 at:u32
//                            (crc = CRC-32 (zlib) of the values as u16 LE; max = the
//                            block's highest value, first at the at-th value, from 0)
//   'D'                      dump the history: DEPTH x u16, G(n-DEPTH .. n-1) for the
//                            next n, oldest first, then 'd'.  The history is rotated
//                            once around, so S and C continue afterwards; 'L' with two
//                            more values in front (any) and these restores the state.
//   'M' v:u32                raise the display maximum to v (the host's maximum of the
//                            run so far, after an 'L')                       -> 'm'
//   'K'                      period search: latch the fingerprint of the current window
//                            as the checkpoint, clear the hit and the count  -> 'k' fp:u64
//   'H'                      period search status -> 'h' fp:u64 chk:u64 since:u64
//                            flags:u8 hit_at:u64  (flags bit 0 hit, bit 1 checkpoint set;
//                            since = values computed since 'K'; hit_at = since at the
//                            first computed value after which fp == chk: the period)
//   'Z' j0:u32 12 x (w:u48 p:u48)   demodulation (demod.sv): channel k gets frequency word
//                            w (f = w / 2^48) and phase p = (n w + 2^35) mod 2^48 for the
//                            heap n of the next computed value; j0 = n mod 2^18, its
//                            position in the sub-block (j0 = 0xFFFFFFFF: off)   -> 'y'
//                            While on, every completed sub-block of 2^18 computed values
//                            gives a record, sent during the next 'C' run before its 'c':
//                            'z' seq:u32 flags:u8 12 x (s1re:i48 s1im:i48 s2re:i64 s2im:i64)
//                            (flags bit 0: a record was lost; see demod.sv for the sums)
// Period search: window_fp.sv keeps a 64-bit fingerprint of the core's history window
// (the last DEPTH values, which determine everything that follows).  After each
// computed value it is compared with the checkpoint; the first match is latched
// (sticky until the next 'K').  The core is never stopped; the host confirms a hit by
// comparing whole windows ('D') p values apart.
// S, C and D continue from where the previous command stopped.
//
// With SPLIT_CHECK defined (build_check.tcl), the board also VERIFIES the values it
// computes: check_top (lanes in block RAM) and check_ddr (bridge + deep lane on the
// DDR2).  Every computed value becomes part of a 16-heap job; the core waits when the
// check falls behind.  More commands:
//   'N' n:u64                the next value that enters the history is heap n (say it
//                            before an 'L': n = n0 - the load's length)       -> 'n'
//   'P' n:u32 n x u16        the prefix G(0 .. n-1) for the check (once after power-up;
//                            the first 16384 also go to check_top's block RAM) -> 'p'
//   'V'                      check status -> 'v' verified:u64 frontier:u64 pending:u32
//                            unres:u32 unres_first:u64 deep_done:u32 fails:u32
//                            pre_len:u32 flags:u8 (bit 0 check error, bit 1 DDR FIFO
//                            error, bit 2 DDR2 calibrated)
//                            verified: every computed heap below it (since the 'N') is
//                            verified -- unless unres > 0: then nothing at or beyond
//                            unres_first counts, and verified stops.
// LEDs: 0 busy, 1 err, 2 MMCM locked, 3 period-search hit, 15..8 progress (top bits of the count);
// 4 demodulation on, 5 a record was lost; with SPLIT_CHECK instead: 4 DDR2 calibrated, 5 the
// core waits for the check, 6 check error or unresolved.
// 7-segment display, in decimal: right group the highest nim-value so far (preloaded or
// computed; cleared by each 'L', raised by 'M'); left group the highest value of the
// current batch (an 'S' or 'C' block; back to 0 once its reply has been sent).
`include "folded_info.svh"   // FOLD_P, FOLD_S, FOLD_DEPTH (gen_folded.py)
`default_nettype none
module nexys_a7_top #(
    parameter int MULT = 10,         // VCO = 100 MHz * MULT (600 .. 1200 MHz)
    parameter int DIVO = 5,          // core clock = VCO / DIVO  (200 MHz)
    parameter int BAUD = 2_000_000
) (
    input  wire        CLK100MHZ,
    input  wire        CPU_RESETN,
    input  wire        UART_TXD_IN,      // from the PC
    output wire        UART_RXD_OUT,     // to the PC
    output wire [15:0] LED,
    output wire [6:0]  SEG,              // CA..CG, active low
    output wire        DP,
    output wire [7:0]  AN                // digit enables, active low; AN[0] rightmost
`ifdef SPLIT_CHECK
    ,
    inout  wire [15:0] ddr2_dq,
    inout  wire [1:0]  ddr2_dqs_n,
    inout  wire [1:0]  ddr2_dqs_p,
    output wire [12:0] ddr2_addr,
    output wire [2:0]  ddr2_ba,
    output wire        ddr2_ras_n,
    output wire        ddr2_cas_n,
    output wire        ddr2_we_n,
    output wire [0:0]  ddr2_ck_p,
    output wire [0:0]  ddr2_ck_n,
    output wire [0:0]  ddr2_cke,
    output wire [0:0]  ddr2_cs_n,
    output wire [1:0]  ddr2_dm,
    output wire [0:0]  ddr2_odt
`endif
);
    localparam int MHZ = 100 * MULT / DIVO;
    localparam int DIV = MHZ * 1_000_000 / BAUD;

    // ---- clock ----
    wire clkfb, clk_mmcm, locked, clk, clk100_mmcm;
    // CLKOUT1: 100 MHz (VCO / 10) for the DDR2 controller's system clock (SPLIT_CHECK;
    // unused and removed otherwise)
    MMCME2_BASE #(.CLKIN1_PERIOD(10.0), .CLKFBOUT_MULT_F(MULT), .CLKOUT0_DIVIDE_F(DIVO),
                  .CLKOUT1_DIVIDE(MULT))
        u_mmcm (.CLKIN1(CLK100MHZ), .CLKFBIN(clkfb), .CLKFBOUT(clkfb), .CLKOUT0(clk_mmcm),
                .LOCKED(locked), .PWRDWN(1'b0), .RST(1'b0),
                .CLKOUT0B(), .CLKOUT1(clk100_mmcm), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(), .CLKOUT3(),
                .CLKOUT3B(), .CLKOUT4(), .CLKOUT5(), .CLKOUT6(), .CLKFBOUTB());
    BUFG u_bufg (.I(clk_mmcm), .O(clk));
    reg [3:0] rst_sh = 4'hF;
    always @(posedge clk) rst_sh <= {rst_sh[2:0], ~(locked & CPU_RESETN)};
    wire rst = rst_sh[3];

    // ---- UART ----
    wire       rx_v;
    wire [7:0] rx_d;
    uart_rx #(.DIV(DIV)) u_rx (.clk(clk), .rst(rst), .rx(UART_TXD_IN), .valid(rx_v), .data(rx_d));
    reg        q_wr;
    reg  [7:0] q_d;
    wire [7:0] f_d;
    wire       f_empty, tx_busy;
    wire [8:0] f_cnt;
    wire       f_pop = !f_empty && !tx_busy;
    byte_fifo #(.LOG(8)) u_fifo   (.clk(clk), .rst(rst), .wr(q_wr), .wdata(q_d), .rd(f_pop),
                                  .rdata(f_d), .empty(f_empty), .count(f_cnt));
    uart_tx #(.DIV(DIV)) u_tx (.clk(clk), .rst(rst), .start(f_pop), .data(f_d), .busy(tx_busy),
                               .tx(UART_RXD_OUT));

    // ---- core ----
    // ce_d / ld_fast_d: what the core does in the NEXT clock (it registers them, so
    // no combinational path from this FSM fans out into the core)
    reg        ce_d, ld_fast_d, ld_slow, ld_fast_q;
    reg  [8:0] ld_data;
    wire       shifting, out_valid, err;
    wire [8:0] out_data, tail;
    officers_folded u_core (.clk(clk), .rst(rst), .ce_d(ce_d), .ld_fast_d(ld_fast_d),
                            .ld_slow(ld_slow), .ld_data(ld_data), .shifting(shifting),
                            .out_valid(out_valid), .out_data(out_data), .err(err),
                            .tail(tail));
    // the oldest history entry as a value: bit 8 from the common flag (odd parity = common)
    wire [8:0] tail_v = {tail[8] ^ ^(tail[7:0] & 8'hEE), tail[7:0]};

    // ---- CRC-32 (reflected, poly EDB88320) of two bytes ----
    function automatic [31:0] crc16(input [31:0] c, input [15:0] d);
        c = c ^ {16'd0, d};
        for (int k = 0; k < 16; k++) c = c[0] ? (c >> 1) ^ 32'hEDB88320 : (c >> 1);
        return c;
    endfunction

    // ---- command FSM ----
    typedef enum logic [3:0] {IDLE, PRE, DECODE, ARG, LOAD_LO, LOAD_HI, LOAD_PUT, RUN, REPLY, D_ROT, D_LO, D_HI,
                              P_LO, P_HI, Z_DATA} st_t;
    st_t st;
    reg [7:0]  cmd;
    reg [31:0] n, left, done;
    reg [2:0]  argi;                    // argument bytes so far ('N' has 8, the others 4)
    reg [7:0]  lo;
    reg [31:0] crc;
    reg [31:0] cyc_lo, cyc_hi;          // cycle counter, carry into the high half one clock later
    reg        cyc_c;
    // flags of `left`, updated together with it, so that no 32-bit compare sits in front
    // of ce_d (which feeds the core's replicated shift enables)
    reg        l_gt2, l_gt1, l_eq1, l_nz;
    reg        room_q, rep_room_q;      // FIFO space, registered (the FIFO has ample margin)
    reg        all_out, all_out2;       // done == n, registered; and one clock later
    // command byte decoded into registered flags (PRE), used in DECODE
    reg        c_I, c_K, c_H, c_D, c_arg, c_V;
    reg [8:0]  last;
    // block maximum: from registered copies of the output (off the critical path)
    reg        bv_q, bv_q2, bgt;        // bgt: bval_q > bmax, registered (values are 8 clocks apart)
    reg [8:0]  bval_q, bval_q2, bmax;
    reg [31:0] bcnt, bmax_at;
    reg [8:0]  lmax = 9'd0;            // the batch maximum on the display (left group)
    reg        lclr = 1'b0;            // clear it once the batch's reply has left the UART
    reg [7:0]  rep [0:47];
    reg [5:0]  rep_n, rep_i;
    reg        gset = 1'b0;             // 'M': raise gmax to gset_v
    reg [8:0]  gset_v;
    // period search (window_fp below): the fingerprint, the checkpoint and the hit
    wire [63:0] fp;                     // fingerprint of the current window
    wire        fp_upd_comp;            // fp just changed for a computed value
    reg  [63:0] chk = 64'd0;            // checkpoint ('K')
    reg         chk_v = 1'b0;           // a checkpoint is set
    reg  [31:0] since_lo = 32'd0, since_hi = 32'd0;  // computed values since the checkpoint;
    reg         since_c = 1'b0;         // the carry reaches since_hi one clock later
    wire [63:0] since = {since_hi, since_lo};
    reg         hit = 1'b0;             // sticky: fp == chk after some computed value
    reg  [63:0] hit_at = 64'd0;         // since at the first hit = the period
    reg         fp_eq = 1'b0, fp_cmp = 1'b0, fp_cmp2 = 1'b0;   // compare stages (registered)
    reg         k_go = 1'b0;            // 'K' decoded: latch the checkpoint in the next clock
    // split check (SPLIT_CHECK; without it these stay constant and are removed)
`ifdef SPLIT_CHECK
    localparam bit CHECK = 1'b1;
`else
    localparam bit CHECK = 1'b0;
`endif
    reg         chk_restart = 1'b0;     // 'N': the next value entering the history is heap chk_nset
    reg  [47:0] chk_nset = 48'd0;
    reg  [63:0] nset_sh = 64'd0;        // 'N' argument bytes, shifted in
    reg         p_restart = 1'b0;       // 'P': a new prefix starts
    reg         p_v = 1'b0;             // 'P': prefix value p_val = G(p_idx)
    reg  [8:0]  p_val = 9'd0;
    reg  [31:0] p_a = 32'd0, p_idx = 32'd0;
    reg         chk_wait = 1'b0;        // the check asks the core to wait (registered)
    wire [47:0] chk_verified, chk_frontier, chk_unres_first;
    wire [31:0] chk_pending, chk_unres, chk_deep_done, chk_fails, chk_pre_len;
    wire        chk_calib, chk_ddr_err, chk_err;
    // demodulation (demod.sv below) and its record sender
    reg         dm_we = 1'b0, dm_start = 1'b0, dm_on_set = 1'b0;
    reg  [3:0]  dm_ch = 4'd0;
    reg  [3:0]  zb = 4'd0;              // 'Z': byte of the current channel (0 .. 11)
    reg  [95:0] zsh = 96'd0;            // 'Z': {p, w} of the current channel, shifted in
    reg  [17:0] dm_j = 18'd0;
    wire        rec_ready, rec_ovf, dm_on;
    wire [31:0] rec_seq;
    wire [223:0] rec_data;
    reg         em_busy = 1'b0;         // a record is being sent
    reg         em_hdr = 1'b0;          // ... its header
    reg         em_load = 1'b0;         // load the next channel's sums
    reg  [3:0]  em_ch = 4'd0;
    reg  [4:0]  em_b = 5'd0;            // bytes left of the header or the channel
    reg  [223:0] em_sh = 224'd0;
    reg         rec_ack = 1'b0;

    reg hi_pending = 0, hi_bit;          // high byte of a streamed value, one clock later
    always @(posedge clk) begin
        hi_pending <= (st == RUN && cmd == "S" && out_valid);
        hi_bit <= out_data[8];
    end

    wire run_end = !l_nz && all_out2;    // RUN: all values are out
    // the core runs in RUN while values are left and there is room for its output;
    // in LOAD_PUT until the slow-loaded value has been shifted in
    wire [31:0] arg = {rx_d, n[31:8]};
    always @(*) begin
        ce_d = 1'b0;
        ld_fast_d = 1'b0;
        ld_slow = (st == LOAD_PUT);
        case (st)
        LOAD_HI:  begin ld_fast_d = rx_v && l_gt2; ce_d = rx_v && !l_gt2; end
        LOAD_PUT: ce_d = !shifting;
        RUN:      ce_d = room_q && !chk_wait && (l_gt1 || (l_eq1 && !shifting));
        D_ROT:    ld_fast_d = l_nz && rep_room_q;      // shift the oldest value back in
        default:  ;
        endcase
    end

    always @(posedge clk) begin
        q_wr <= 1'b0;
        gset <= 1'b0;
        ld_fast_q <= ld_fast_d;
        room_q <= (cmd == "C") || (f_cnt < 9'd240);
        rep_room_q <= f_cnt < 9'd250;
        all_out <= (done == n);              // one clock late; done only grows during a run
        all_out2 <= all_out;                 // the block maximum needs one clock more
        c_I <= cmd == "I"; c_K <= cmd == "K"; c_H <= cmd == "H"; c_D <= cmd == "D";
        c_arg <= cmd == "L" || cmd == "S" || cmd == "C" || cmd == "M" || cmd == "Z" || (CHECK && (cmd == "N" || cmd == "P"));
        c_V <= CHECK && cmd == "V";
        chk_restart <= 1'b0;
        p_restart <= 1'b0;
        p_v <= 1'b0;
        dm_we <= 1'b0;
        dm_start <= 1'b0;
        rec_ack <= 1'b0;
        cyc_hi <= cyc_hi + cyc_c;            // (ARG below overrides these on a new command)
        cyc_c <= 1'b0;
        bv_q <= (st == RUN) && out_valid;
        bval_q <= out_data;
        bv_q2 <= bv_q;
        bval_q2 <= bval_q;
        bgt <= bval_q > bmax;
        // period search.  Clock U (fp_upd_comp high): fp is new; count the value (low
        // half) and compare.  U+1: the carry goes into the high half.  U+2: since includes
        // this value in both halves; latch the first hit.  (Computed values come every
        // P = 8 clocks, so fp and fp_eq hold meanwhile.)
        fp_eq   <= fp == chk;
        fp_cmp  <= fp_upd_comp;
        fp_cmp2 <= fp_cmp;
        since_c <= 1'b0;
        if (fp_upd_comp) {since_c, since_lo} <= {1'b0, since_lo} + 33'd1;
        since_hi <= since_hi + since_c;
        if (fp_cmp2 && fp_eq && chk_v && !hit) begin hit <= 1'b1; hit_at <= since; end
        // 'K', one clock after DECODE (no value is in flight while the FSM is idle)
        k_go <= 1'b0;
        if (k_go) begin
            chk <= fp; chk_v <= 1'b1; hit <= 1'b0; hit_at <= 64'd0;
            since_lo <= 32'd0; since_hi <= 32'd0; since_c <= 1'b0;
        end
        if (rst) begin
            st <= IDLE;
            chk_v <= 1'b0; hit <= 1'b0;
        end else case (st)
        // the command byte is registered first: its decode (many reply registers) does not
        // sit behind the UART's output
        IDLE: if (rx_v) begin cmd <= rx_d; st <= PRE; end
        PRE:  st <= DECODE;                  // the c_* flags are computed from cmd
        DECODE: begin
            argi <= 0; n <= 0; st <= IDLE;
            if (c_I) begin
                rep[0] <= "I"; rep[1] <= 8'(`FOLD_P); rep[2] <= 8'(MHZ); rep[3] <= 8'(MHZ >> 8);
                {rep[7], rep[6], rep[5], rep[4]} <= 32'(`FOLD_DEPTH);
                {rep[9], rep[8]} <= 16'(`FOLD_S);
                rep_n <= 10; rep_i <= 0; st <= REPLY;
            end else if (c_K) begin
                // no value is in flight while idle, so fp is the window's fingerprint
                k_go <= 1'b1;
                rep[0] <= "k";
                {rep[8], rep[7], rep[6], rep[5], rep[4], rep[3], rep[2], rep[1]} <= fp;
                rep_n <= 9; rep_i <= 0; st <= REPLY;
            end else if (c_H) begin
                rep[0] <= "h";
                {rep[8], rep[7], rep[6], rep[5], rep[4], rep[3], rep[2], rep[1]} <= fp;
                {rep[16], rep[15], rep[14], rep[13], rep[12], rep[11], rep[10], rep[9]} <= chk;
                {rep[24], rep[23], rep[22], rep[21], rep[20], rep[19], rep[18], rep[17]} <= since;
                rep[25] <= {6'd0, chk_v, hit};
                {rep[33], rep[32], rep[31], rep[30], rep[29], rep[28], rep[27], rep[26]} <= hit_at;
                rep_n <= 34; rep_i <= 0; st <= REPLY;
            end else if (c_D) begin
                left <= 32'(`FOLD_DEPTH); l_nz <= 1'b1; st <= D_ROT;
            end else if (c_V) begin
                rep[0] <= "v";
                {rep[8], rep[7], rep[6], rep[5], rep[4], rep[3], rep[2], rep[1]} <= 64'(chk_verified);
                {rep[16], rep[15], rep[14], rep[13], rep[12], rep[11], rep[10], rep[9]} <= 64'(chk_frontier);
                {rep[20], rep[19], rep[18], rep[17]} <= chk_pending;
                {rep[24], rep[23], rep[22], rep[21]} <= chk_unres;
                {rep[32], rep[31], rep[30], rep[29], rep[28], rep[27], rep[26], rep[25]} <= 64'(chk_unres_first);
                {rep[36], rep[35], rep[34], rep[33]} <= chk_deep_done;
                {rep[40], rep[39], rep[38], rep[37]} <= chk_fails;
                {rep[44], rep[43], rep[42], rep[41]} <= chk_pre_len;
                rep[45] <= {5'd0, chk_calib, chk_ddr_err, chk_err};
                rep_n <= 46; rep_i <= 0; st <= REPLY;
            end else if (c_arg) st <= ARG;
        end
        ARG: if (rx_v) begin
            n <= arg;
            argi <= argi + 1;
            nset_sh <= {rx_d, nset_sh[63:8]};
            if (cmd == "N") begin
                if (argi == 7) begin
                    chk_nset <= {rx_d, nset_sh[63:8]};
                    chk_restart <= 1'b1;
                    rep[0] <= "n"; rep_n <= 1; rep_i <= 0; st <= REPLY;
                end
            end else if (argi == 3) begin
                left <= arg;
                l_gt2 <= arg > 2; l_gt1 <= arg > 1; l_eq1 <= arg == 1; l_nz <= arg != 0;
                done <= 0; crc <= 32'hFFFFFFFF; cyc_lo <= 0; cyc_hi <= 0; cyc_c <= 1'b0;
                bcnt <= 0; bmax <= 0; bmax_at <= 0;
                if (cmd == "M") begin
                    gset <= 1'b1; gset_v <= arg[8:0];
                    rep[0] <= "m"; rep_n <= 1; rep_i <= 0; st <= REPLY;
                end else if (cmd == "P") begin
                    p_restart <= 1'b1; p_a <= 0; st <= P_LO;
                end else if (cmd == "Z") begin
                    dm_j <= arg[17:0]; dm_on_set <= arg != 32'hFFFFFFFF;
                    dm_ch <= 4'd0; zb <= 4'd0; st <= Z_DATA;
                end else st <= (cmd == "L") ? LOAD_LO : RUN;
            end
        end
        LOAD_LO: if (!l_nz) begin rep[0] <= "l"; rep_n <= 1; rep_i <= 0; st <= REPLY; end
                 else if (rx_v) begin lo <= rx_d; st <= LOAD_HI; end
        LOAD_HI: if (rx_v) begin
            ld_data <= {rx_d[0], lo};
            if (l_gt2) begin                                           // fast shift next clock
                left <= left - 1; st <= LOAD_LO;
                l_gt2 <= left > 3; l_gt1 <= 1'b1; l_eq1 <= 1'b0; l_nz <= 1'b1;
            end
            else st <= LOAD_PUT;
        end
        LOAD_PUT: if (shifting) begin                                 // left is 2 or 1
            left <= left - 1; st <= LOAD_LO;
            l_gt2 <= 1'b0; l_gt1 <= 1'b0; l_eq1 <= left == 2; l_nz <= left == 2;
        end
        RUN: begin
            if (bv_q2) begin                     // the last value lands 1 clock before all_out2
                bcnt <= bcnt + 1;
                if (bgt) begin bmax <= bval_q2; bmax_at <= bcnt; lmax <= bval_q2; end
            end
            if (l_nz) {cyc_c, cyc_lo} <= {1'b0, cyc_lo} + 33'd1;
            if (shifting) begin
                left <= left - 1;
                l_gt2 <= left > 3; l_gt1 <= left > 2; l_eq1 <= left == 2; l_nz <= left != 1;
            end
            if (out_valid) begin
                crc <= crc16(crc, {7'd0, out_data});
                last <= out_data;
                done <= done + 1;
                if (cmd == "S") begin q_wr <= 1'b1; q_d <= out_data[7:0]; end
            end
            if (run_end && !em_busy) begin
                if (cmd == "S") begin rep[0] <= "s"; rep[1] <= {7'd0, err}; rep_n <= 2; end
                else begin
                    rep[0] <= "c";
                    {rep[4], rep[3], rep[2], rep[1]} <= ~crc;
                    {rep[12], rep[11], rep[10], rep[9], rep[8], rep[7], rep[6], rep[5]} <= {cyc_hi, cyc_lo};
                    {rep[14], rep[13]} <= {7'd0, last};
                    rep[15] <= {7'd0, err};
                    {rep[17], rep[16]} <= {7'd0, bmax};
                    {rep[21], rep[20], rep[19], rep[18]} <= bmax_at;
                    rep_n <= 22;
                end
                rep_i <= 0; st <= REPLY;
            end
        end
        // dump: one rotation step per value; tail is H[DEPTH-1] as of the previous clock, and
        // the last shift was 3 clocks ago, so it is the entry the shift in the next clock moves out
        D_ROT: if (!l_nz) begin rep[0] <= "d"; rep_n <= 1; rep_i <= 0; st <= REPLY; end
               else if (rep_room_q) begin ld_data <= tail_v; st <= D_LO; end
        D_LO:  begin q_wr <= 1'b1; q_d <= ld_data[7:0]; st <= D_HI; end
        D_HI:  begin
            q_wr <= 1'b1; q_d <= {7'd0, ld_data[8]};
            left <= left - 1; l_nz <= left != 1; st <= D_ROT;
        end
        // 'P': prefix values to the check (no core involved)
        P_LO: if (!l_nz) begin rep[0] <= "p"; rep_n <= 1; rep_i <= 0; st <= REPLY; end
              else if (rx_v) begin lo <= rx_d; st <= P_HI; end
        P_HI: if (rx_v) begin
            p_v <= 1'b1; p_val <= {rx_d[0], lo}; p_idx <= p_a; p_a <= p_a + 1;
            left <= left - 1; l_nz <= left != 1; st <= P_LO;
        end
        // 'Z': 12 bytes per channel, {p, w} little-endian; then restart the demodulation
        Z_DATA: if (dm_we && dm_ch == 4'd11) begin
                    dm_start <= 1'b1;
                    rep[0] <= "y"; rep_n <= 1; rep_i <= 0; st <= REPLY;
                end else if (dm_we) dm_ch <= dm_ch + 1'b1;
                else if (rx_v) begin
                    zsh <= {rx_d, zsh[95:8]};
                    zb  <= (zb == 4'd11) ? 4'd0 : zb + 1'b1;
                    if (zb == 4'd11) dm_we <= 1'b1;
                end
        REPLY: if (rep_i == rep_n) begin
                   st <= IDLE;
                   if (cmd == "S" || cmd == "C") lclr <= 1'b1;   // the batch's reply is queued
               end
               else if (rep_room_q) begin q_wr <= 1'b1; q_d <= rep[rep_i]; rep_i <= rep_i + 1; end
        default: st <= IDLE;
        endcase
        // record sender: only during a 'C' run (nothing else writes to the UART then),
        // never started when the run is about to end; the run waits until it is done
        if (!em_busy) begin
            // !rec_ack: the record just sent is cleared in demod.sv one clock after the ack
            if (st == RUN && cmd == "C" && rec_ready && !rec_ack && !run_end) begin
                em_busy <= 1'b1; em_hdr <= 1'b1; em_b <= 5'd6;
                em_sh[47:0] <= {7'd0, rec_ovf, rec_seq, 8'h7A};      // 'z' seq flags
            end
        end else if (em_load) begin
            em_sh <= rec_data; em_b <= 5'd28; em_load <= 1'b0;
        end else if (rep_room_q && !q_wr) begin
            q_wr <= 1'b1; q_d <= em_sh[7:0]; em_sh <= em_sh >> 8;
            em_b <= em_b - 1'b1;
            if (em_b == 5'd1) begin
                if (em_hdr) begin em_hdr <= 1'b0; em_ch <= 4'd0; em_load <= 1'b1; end
                else if (em_ch == 4'd11) begin em_busy <= 1'b0; rec_ack <= 1'b1; end
                else begin em_ch <= em_ch + 1'b1; em_load <= 1'b1; end
            end
        end
        // the high byte of a streamed value goes one clock after the low byte
        if (st == RUN && cmd == "S" && hi_pending) begin q_wr <= 1'b1; q_d <= {7'd0, hi_bit}; end
        // the reply has been sent (FIFO empty, last stop bit done): the display's batch
        // maximum goes back to 0
        if (lclr && f_empty && !tx_busy && !q_wr) begin lmax <= 9'd0; lclr <= 1'b0; end
    end

    // ---- highest nim-value so far (loaded and computed), on the 7-segment display ----
    reg  [8:0] gmax;
    wire       g_new = out_valid | ld_fast_q | (ld_slow & shifting);
    wire [8:0] g_val = out_valid ? out_data : ld_data;
    reg        g_new_q = 1'b0;           // registered first: the compare is not timing-critical
    reg  [8:0] g_val_q;
    reg        g_comp_q = 1'b0;          // ... and the value was computed (not loaded)
    always @(posedge clk) begin
        g_new_q <= g_new;
        g_val_q <= g_val;
        g_comp_q <= out_valid;
        if (rst || (st == IDLE && rx_v && rx_d == "L")) gmax <= 9'd0;
        else if (gset && gset_v > gmax) gmax <= gset_v;
        else if (g_new_q && g_val_q > gmax) gmax <= g_val_q;
    end
    // ---- period search: fingerprint of the history window (one event per shift) ----
    window_fp #(.DEPTH(`FOLD_DEPTH)) u_fp (.clk(clk), .ev(g_new_q), .comp(g_comp_q), .v(g_val_q),
                                           .fp(fp), .upd(), .upd_comp(fp_upd_comp));

    seg7_dec3x2 u_seg (.clk(clk), .value_r(gmax), .value_l(lmax), .seg(SEG), .dp(DP), .an(AN));

    // ---- split check ----
    // It sees every value entering the history (loaded: comp = 0, computed: comp = 1),
    // except the dump's rotation ('D' shifts the window once around: no new heaps).
    // g_new_q is ld_fast_d two clocks late, and so is rot_q2.
    reg rot_q = 1'b0, rot_q2 = 1'b0;
    always @(posedge clk) begin
        rot_q  <= (st == D_ROT) && ld_fast_d;
        rot_q2 <= rot_q;
    end
`ifdef SPLIT_CHECK
`ifndef CHECK_NS
`define CHECK_NS 9
`endif
    localparam int GS = 16, NS = `CHECK_NS, NC = 2, KP = 16384;
    if (MHZ != 200) $error("SPLIT_CHECK: the core clock is the DDR2 controller's 200 MHz reference clock");
    wire             ck_ev = g_new_q && !rot_q2;
    wire             stall_top, stall_ddr, f_v, f_pop_c, sk_busy;
    wire [47:0]      f_n0;
    wire [GS-1:0]    f_mask;
    check_top #(.GS(GS), .NS(NS), .NC(NC), .KP(KP)) u_chk (
        .clk(clk), .pw_en(p_v && p_idx < KP), .pw_a(p_idx[$clog2(KP)-1:0]), .pw_v(p_val),
        .restart(chk_restart), .n_set(chk_nset), .ev(ck_ev), .comp(g_comp_q), .v(g_val_q),
        .stall(stall_top), .frontier(chk_frontier), .f_v(f_v), .f_n0(f_n0), .f_mask(f_mask),
        .f_pop(f_pop_c), .f_count(chk_fails), .sk_busy(sk_busy), .err(chk_err));

    // DDR2 controller: system clock 100 MHz from the MMCM (no input buffer in the
    // MIG), reference clock = the core clock (200 MHz); user clock uclk 81.25 MHz
    wire          clk100;
    BUFG u_bufg100 (.I(clk100_mmcm), .O(clk100));
    wire          uclk, ui_rst, calib;
    wire [26:0]   app_addr;
    wire [2:0]    app_cmd;
    wire          app_en, app_rdy, app_wdf_wren, app_wdf_end, app_wdf_rdy, app_rd_data_valid;
    wire [127:0]  app_wdf_data, app_rd_data;
    wire [15:0]   app_wdf_mask;
    ddr2_mig u_mig (
        .ddr2_addr(ddr2_addr), .ddr2_ba(ddr2_ba), .ddr2_cas_n(ddr2_cas_n), .ddr2_ck_n(ddr2_ck_n),
        .ddr2_ck_p(ddr2_ck_p), .ddr2_cke(ddr2_cke), .ddr2_ras_n(ddr2_ras_n), .ddr2_we_n(ddr2_we_n),
        .ddr2_dq(ddr2_dq), .ddr2_dqs_n(ddr2_dqs_n), .ddr2_dqs_p(ddr2_dqs_p), .ddr2_cs_n(ddr2_cs_n),
        .ddr2_dm(ddr2_dm), .ddr2_odt(ddr2_odt), .init_calib_complete(calib),
        .app_addr(app_addr), .app_cmd(app_cmd), .app_en(app_en), .app_wdf_data(app_wdf_data),
        .app_wdf_end(app_wdf_end), .app_wdf_wren(app_wdf_wren), .app_rd_data(app_rd_data),
        .app_rd_data_end(), .app_rd_data_valid(app_rd_data_valid), .app_rdy(app_rdy),
        .app_wdf_rdy(app_wdf_rdy), .app_sr_req(1'b0), .app_ref_req(1'b0), .app_zq_req(1'b0),
        .app_sr_active(), .app_ref_ack(), .app_zq_ack(), .ui_clk(uclk), .ui_clk_sync_rst(ui_rst),
        .app_wdf_mask(app_wdf_mask), .sys_clk_i(clk100), .clk_ref_i(clk),
        .sys_rst(locked & CPU_RESETN));            // active low
    reg urst = 1'b1;
    always @(posedge uclk) urst <= ui_rst || !calib;

    check_ddr #(.GS(GS)) u_ddr (
        .clk(clk), .rst(rst), .restart(chk_restart), .n_set(chk_nset), .ev(ck_ev), .v(g_val_q),
        .p_restart(p_restart), .p_v(p_v), .p_val(p_val),
        .f_v(f_v), .f_n0(f_n0), .f_mask(f_mask), .f_pop(f_pop_c), .f_count(chk_fails),
        .sk_busy(sk_busy), .frontier(chk_frontier),
        .verified(chk_verified), .pending(chk_pending), .unres(chk_unres),
        .unres_first(chk_unres_first), .pre_len(chk_pre_len), .deep_done(chk_deep_done),
        .ddr_err(chk_ddr_err), .stall_ddr(stall_ddr),
        .uclk(uclk), .urst(urst), .app_addr(app_addr), .app_cmd(app_cmd), .app_en(app_en),
        .app_rdy(app_rdy), .app_wdf_data(app_wdf_data), .app_wdf_wren(app_wdf_wren),
        .app_wdf_end(app_wdf_end), .app_wdf_mask(app_wdf_mask), .app_wdf_rdy(app_wdf_rdy),
        .app_rd_data(app_rd_data), .app_rd_data_valid(app_rd_data_valid));

    (* ASYNC_REG = "TRUE" *) reg [1:0] calib_s = 2'b00;      // status only
    always @(posedge clk) begin
        calib_s  <= {calib_s[0], calib};
        chk_wait <= stall_top || stall_ddr;
    end
    assign chk_calib = calib_s[1];
`else
    assign {chk_verified, chk_frontier, chk_unres_first} = '0;
    assign {chk_pending, chk_unres, chk_deep_done, chk_fails, chk_pre_len} = '0;
    assign {chk_calib, chk_ddr_err, chk_err} = '0;
`endif
    // ---- demodulation of the computed values (registered copies, off the core) ----
    demod #(.NCH(12), .HLOG(18), .TABLE("demod_table.hex")) u_dm (
        .clk(clk), .rst(rst), .cfg_we(dm_we), .cfg_ch(dm_ch), .cfg_w(zsh[47:0]), .cfg_p(zsh[95:48]),
        .cfg_start(dm_start), .cfg_on(dm_on_set), .cfg_j(dm_j), .v_valid(bv_q), .v(bval_q),
        .rec_ready(rec_ready), .rec_seq(rec_seq), .rec_ovf(rec_ovf), .rd_ch(em_ch), .rd_data(rec_data),
        .rec_ack(rec_ack), .on(dm_on));

    assign LED[0] = st != IDLE;
    assign LED[1] = err;
    assign LED[2] = locked;
    assign LED[3] = hit;
`ifdef SPLIT_CHECK
    assign LED[4] = chk_calib;
    assign LED[5] = chk_wait;
    assign LED[6] = chk_err || chk_ddr_err || chk_unres != 0;
    assign LED[7] = 1'b0;
`else
    assign LED[4] = dm_on;
    assign LED[5] = rec_ovf;
    assign LED[7:6] = 2'd0;
`endif
    assign LED[15:8] = done[31:24];
endmodule

// Two values 0..511 in decimal, each on the right three digits of its group of four
// (value_r on digits 2..0, value_l on 6..4; leading zeros blank), multiplexed at about
// 140 Hz per digit cycle.
module seg7_dec3x2 (
    input  wire       clk,
    input  wire [8:0] value_r,
    input  wire [8:0] value_l,
    output reg  [6:0] seg,
    output wire       dp,
    output reg  [7:0] an
);
    // sequential double dabble (no division logic in the 200 MHz domain): 9 shifts,
    // then the result is latched and the next conversion starts
    reg [11:0] bcd [0:1], acc [0:1];    // [0] right, [1] left
    reg [8:0]  sh [0:1];
    reg [3:0]  it = 0;
    initial for (int g = 0; g < 2; g++) begin bcd[g] = 0; acc[g] = 0; sh[g] = 0; end
    always @(posedge clk) begin
        if (it == 0) begin
            bcd[0] <= acc[0]; bcd[1] <= acc[1];
            sh[0] <= value_r; sh[1] <= value_l;
            acc[0] <= 0; acc[1] <= 0; it <= 9;
        end else begin
            for (int g = 0; g < 2; g++) begin
                logic [11:0] a;
                a = acc[g];
                for (int k = 0; k < 3; k++) if (a[4*k +: 4] >= 5) a[4*k +: 4] = a[4*k +: 4] + 4'd3;
                acc[g] <= {a[10:0], sh[g][8]};
                sh[g]  <= {sh[g][7:0], 1'b0};
            end
            it <= it - 1;
        end
    end
    reg [19:0] cnt = 0;
    always @(posedge clk) cnt <= cnt + 1;
    wire [2:0] d = cnt[19:17];
    wire [11:0] b = bcd[d[2]];          // digits 3..0 the right value, 7..4 the left
    reg  [3:0] nib;
    reg        on;
    always @(*) begin
        case (d[1:0])
            2'd0:    begin nib = b[3:0];  on = 1'b1; end
            2'd1:    begin nib = b[7:4];  on = b[11:4] != 0; end
            2'd2:    begin nib = b[11:8]; on = b[11:8] != 0; end
            default: begin nib = 4'd0;    on = 1'b0; end
        endcase
    end
    always @(posedge clk) begin
        an <= on ? ~(8'd1 << d) : 8'hFF;
        case (nib)                      // gfedcba, active low
            4'd0: seg <= ~7'h3F;  4'd1: seg <= ~7'h06;  4'd2: seg <= ~7'h5B;  4'd3: seg <= ~7'h4F;
            4'd4: seg <= ~7'h66;  4'd5: seg <= ~7'h6D;  4'd6: seg <= ~7'h7D;  4'd7: seg <= ~7'h07;
            4'd8: seg <= ~7'h7F;  4'd9: seg <= ~7'h6F;  default: seg <= 7'h7F;
        endcase
    end
    assign dp = 1'b1;
endmodule
`default_nettype wire
