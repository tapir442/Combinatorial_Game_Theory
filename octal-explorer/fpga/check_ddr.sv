// =============================================================================
// check_ddr.sv -- the DDR2 side of the split check: bridge + deep lane
//
// STATUS: functional test tb_check_full.sv (with check_top and a MIG model).
//
// Two clock domains: clk (the core's, 200 MHz) and uclk (the MIG's user clock,
// 81.25 MHz).  All crossings are XPM asynchronous FIFOs, except n_lo and
// pre_len, which only change while the deep lane is idle (see below).
//
// -----------------------------------------------------------------------------
// clk side
// -----------------------------------------------------------------------------
//   ring packer    every value entering the history (ev / v, from heap n_set on
//                  after `restart`) goes into 16-bit slot n mod 8 of a word; a
//                  full word (heaps 8k .. 8k+7) goes to DDR2.  n_lo = n_set + 16:
//                  the first slots of a load are not trusted (the first word is
//                  partly empty, and a restoring 'L' puts two arbitrary values
//                  in front).
//   prefix packer  p_v values G(0), G(1), ... ('P' from the host, p_restart
//                  first) into prefix words; pre_len = values in complete words.
//   expander       takes check_top's fail entries (n0, mask) and hands the deep
//                  lane one heap at a time.
//   bookkeeping    pending = heaps handed out and not yet answered.  The check
//                  is complete below check_top's frontier when no fail entry is
//                  on its way (sk_busy), none is left in check_top's FIFO
//                  (f_count == popped), none is being expanded and none is
//                  pending: `verified` takes the frontier at such moments.  An
//                  unresolved heap (the deep lane could not settle it) stops
//                  `verified` for good, below that heap (see the proof sketch
//                  in check_top: a frontier never passes a job whose fail entry
//                  is not yet counted).
//   stall_ddr      the ring FIFO is nearly full: the core must wait.
//
// -----------------------------------------------------------------------------
// uclk side: check_deep, with the MIG's native interface passed through
// -----------------------------------------------------------------------------
// =============================================================================
`default_nettype none
module check_ddr #(
    parameter int GS  = 16,
    parameter int LGP = 21,
    parameter int LGR = 22
) (
    input  wire               clk,
    input  wire               rst,         // clk domain, high for a few clocks after power-up
    // ---- values (the check's feed) ----
    input  wire               restart,
    input  wire [47:0]        n_set,
    input  wire               ev,
    input  wire [8:0]         v,
    // ---- prefix ----
    input  wire               p_restart,
    input  wire               p_v,
    input  wire [8:0]         p_val,
    // ---- check_top ----
    input  wire               f_v,
    input  wire [47:0]        f_n0,
    input  wire [GS-1:0]      f_mask,
    output wire               f_pop,
    input  wire [31:0]        f_count,
    input  wire               sk_busy,
    input  wire [47:0]        frontier,
    // ---- status (clk) ----
    output reg  [47:0]        verified = 0,
    output reg  [31:0]        pending = 0,
    output reg  [31:0]        unres = 0,   // unresolved heaps
    output reg  [47:0]        unres_first = 0,
    output reg  [31:0]        pre_len = 0,
    output reg  [31:0]        deep_done = 0, // heaps the deep lane settled
    output reg                ddr_err = 0, // sticky: a FIFO overflowed
    output reg                stall_ddr = 0,
    // ---- MIG (uclk) ----
    input  wire               uclk,
    input  wire               urst,        // ui_clk_sync_rst or not calibrated
    output wire [26:0]        app_addr,
    output wire [2:0]         app_cmd,
    output wire               app_en,
    input  wire               app_rdy,
    output wire [127:0]       app_wdf_data,
    output wire               app_wdf_wren,
    output wire               app_wdf_end,
    output wire [15:0]        app_wdf_mask,
    input  wire               app_wdf_rdy,
    input  wire [127:0]       app_rd_data,
    input  wire               app_rd_data_valid
);
    // =========================================================================
    // clk side: packers
    // =========================================================================
    reg  [47:0]  rn = 0;                   // heap of the next ring value
    reg  [127:0] rword = 0;
    reg          rpush = 0;                // a ring word is complete (one clock)
    reg  [127:0] rpush_d = 0;
    reg  [44:0]  rpush_k = 0;              // its heap / 8
    reg  [47:0]  n_lo_c = 0;

    reg  [LGP+2:0] pn = 0;                 // next prefix value
    reg  [127:0] pword = 0;
    reg          ppend = 0;                // a prefix word waits for the FIFO
    reg  [127:0] ppend_d = 0;
    reg  [LGP-1:0] ppend_a = 0;

    // write FIFO entry: {ring, ring ? heap/8 : prefix word, data}
    wire         wf_full, wf_pfull, wf_busy;
    reg          wf_en = 0;
    reg  [173:0] wf_din = 0;

    always_ff @(posedge clk) begin
        rpush <= 1'b0;
        wf_en <= 1'b0;
        if (restart) begin
            rn <= n_set;
            n_lo_c <= n_set + 48'd16;
        end else if (ev) begin
            rword[rn[2:0]*16 +: 16] <= {7'd0, v};
            if (rn[2:0] == 3'd7) begin
                rpush   <= 1'b1;
                rpush_d <= {7'd0, v, rword[111:0]};
                rpush_k <= rn[47:3];
            end
            rn <= rn + 1'b1;
        end
        if (p_restart) begin
            pn <= 0; ppend <= 1'b0; pre_len <= 0;
        end else if (p_v) begin
            pword[pn[2:0]*16 +: 16] <= {7'd0, p_val};
            if (pn[2:0] == 3'd7) begin
                ppend   <= 1'b1;            // (values come from the UART: far apart)
                ppend_d <= {7'd0, p_val, pword[111:0]};
                ppend_a <= pn[LGP+2:3];
            end
            pn <= pn + 1'b1;
        end
        // into the FIFO: ring words first; a prefix word waits for a free clock
        if (rpush) begin
            wf_en  <= 1'b1;
            wf_din <= {1'b1, rpush_k, rpush_d};
            if (wf_full) ddr_err <= 1'b1;
        end else if (ppend && !wf_full && !p_v) begin
            wf_en   <= 1'b1;
            wf_din  <= {1'b0, 45'(ppend_a), ppend_d};
            ppend   <= 1'b0;
            pre_len <= {ppend_a, 3'b000} + 32'd8;
        end
        stall_ddr <= wf_pfull;
        if (rst) ddr_err <= 1'b0;
    end

    // =========================================================================
    // clk side: expander and bookkeeping
    // =========================================================================
    wire         jf_full, jf_busy;
    reg          jf_en = 0;
    reg  [47:0]  jf_din = 0;
    reg          ex_busy = 0;
    reg  [47:0]  ex_n0 = 0;
    reg  [GS-1:0] ex_m = 0;
    reg  [$clog2(GS)-1:0] ex_i = 0;
    reg  [31:0]  popped = 0;
    assign f_pop = f_v && !ex_busy && !rst;

    // results from the deep lane
    wire         rf_empty;
    wire [48:0]  rf_dout;
    wire         rf_rd = !rf_empty;

    reg          clear_q = 0;
    reg  [47:0]  front_q = 0;
    always_ff @(posedge clk) begin
        jf_en <= 1'b0;
        if (f_pop) begin
            ex_busy <= 1'b1; ex_n0 <= f_n0; ex_m <= f_mask; ex_i <= 0;
            popped  <= popped + 1'b1;
        end else if (ex_busy && !jf_full) begin
            if (ex_m[ex_i]) begin
                jf_en  <= 1'b1;
                jf_din <= ex_n0 + 48'(ex_i);
            end
            ex_i <= ex_i + 1'b1;
            if (ex_i == $clog2(GS)'(GS - 1)) ex_busy <= 1'b0;
        end
        // pending: +1 per heap handed out, -1 per answer
        pending <= pending + (jf_en ? 32'd1 : 32'd0) - (rf_rd ? 32'd1 : 32'd0);
        if (rf_rd) begin
            if (rf_dout[48]) deep_done <= deep_done + 1'b1;
            else begin
                if (unres == 0) unres_first <= rf_dout[47:0];
                unres <= unres + 1'b1;
            end
        end
        // verified: the frontier, taken only when nothing is open
        clear_q <= !sk_busy && f_count == popped && !f_v && !ex_busy && !jf_en && pending == 0 && !rf_rd;
        front_q <= frontier;
        if (clear_q && unres == 0) verified <= front_q;
        if (restart) begin verified <= n_set; unres <= 0; end
    end

    // =========================================================================
    // Crossings
    // =========================================================================
    wire         wf_empty, jf_empty, rf_full;
    wire [173:0] wf_dout;
    wire [47:0]  jf_dout;
    wire         w_pop, j_pop, r_v, r_ok;
    wire [47:0]  r_n;

    xpm_fifo_async #(.FIFO_MEMORY_TYPE("block"), .FIFO_WRITE_DEPTH(512), .WRITE_DATA_WIDTH(174),
                     .READ_MODE("fwft"), .FIFO_READ_LATENCY(0), .PROG_FULL_THRESH(400),
                     .USE_ADV_FEATURES("0002"), .CDC_SYNC_STAGES(2))
        u_wf (.sleep(1'b0), .rst(rst), .wr_clk(clk), .wr_en(wf_en), .din(wf_din), .full(wf_full),
              .prog_full(wf_pfull), .wr_data_count(), .overflow(), .wr_rst_busy(wf_busy), .almost_full(),
              .wr_ack(), .rd_clk(uclk), .rd_en(w_pop), .dout(wf_dout), .empty(wf_empty), .prog_empty(),
              .rd_data_count(), .underflow(), .rd_rst_busy(), .almost_empty(), .data_valid(),
              .injectsbiterr(1'b0), .injectdbiterr(1'b0), .sbiterr(), .dbiterr());
    xpm_fifo_async #(.FIFO_MEMORY_TYPE("block"), .FIFO_WRITE_DEPTH(512), .WRITE_DATA_WIDTH(48),
                     .READ_MODE("fwft"), .FIFO_READ_LATENCY(0), .USE_ADV_FEATURES("0000"),
                     .CDC_SYNC_STAGES(2))
        u_jf (.sleep(1'b0), .rst(rst), .wr_clk(clk), .wr_en(jf_en), .din(jf_din), .full(jf_full),
              .prog_full(), .wr_data_count(), .overflow(), .wr_rst_busy(jf_busy), .almost_full(),
              .wr_ack(), .rd_clk(uclk), .rd_en(j_pop), .dout(jf_dout), .empty(jf_empty), .prog_empty(),
              .rd_data_count(), .underflow(), .rd_rst_busy(), .almost_empty(), .data_valid(),
              .injectsbiterr(1'b0), .injectdbiterr(1'b0), .sbiterr(), .dbiterr());
    // results: written in uclk (reset from the clk side as well: the XPM FIFO
    // takes its reset in the write domain, so it is synchronized there)
    reg [2:0] urst_rf = 3'b111;
    always_ff @(posedge uclk) urst_rf <= {urst_rf[1:0], rst};
    xpm_fifo_async #(.FIFO_MEMORY_TYPE("distributed"), .FIFO_WRITE_DEPTH(32), .WRITE_DATA_WIDTH(49),
                     .READ_MODE("fwft"), .FIFO_READ_LATENCY(0), .USE_ADV_FEATURES("0000"),
                     .CDC_SYNC_STAGES(2))
        u_rf (.sleep(1'b0), .rst(urst_rf[2]), .wr_clk(uclk), .wr_en(r_v), .din({r_ok, r_n}), .full(rf_full),
              .prog_full(), .wr_data_count(), .overflow(), .wr_rst_busy(), .almost_full(),
              .wr_ack(), .rd_clk(clk), .rd_en(rf_rd), .dout(rf_dout), .empty(rf_empty), .prog_empty(),
              .rd_data_count(), .underflow(), .rd_rst_busy(), .almost_empty(), .data_valid(),
              .injectsbiterr(1'b0), .injectdbiterr(1'b0), .sbiterr(), .dbiterr());
    // (rf_full cannot happen: the deep lane answers one heap per several hundred
    //  uclk clocks at least, and the clk side reads one per clock)

    // quasi-static: n_lo changes at a restart, pre_len while loading the prefix;
    // the host does neither while the deep lane has work
    (* ASYNC_REG = "TRUE" *) reg [47:0] n_lo_s1 = 0, n_lo_s2 = 0;
    (* ASYNC_REG = "TRUE" *) reg [31:0] pl_s1 = 0, pl_s2 = 0;
    always_ff @(posedge uclk) begin
        n_lo_s1 <= n_lo_c; n_lo_s2 <= n_lo_s1;
        pl_s1   <= pre_len; pl_s2 <= pl_s1;
    end

    check_deep #(.LGP(LGP), .LGR(LGR)) u_deep (
        .clk(uclk), .rst(urst),
        .w_v(!wf_empty), .w_ring(wf_dout[173]), .w_n({wf_dout[172:128], 3'b000}),
        .w_pa(wf_dout[128 +: LGP]), .w_d(wf_dout[127:0]), .w_pop,
        .n_lo(n_lo_s2), .pre_len(pl_s2),
        .j_v(!jf_empty), .j_n(jf_dout), .j_pop,
        .r_v, .r_n, .r_ok, .wr_upto(),
        .app_addr, .app_cmd, .app_en, .app_rdy, .app_wdf_data, .app_wdf_wren, .app_wdf_end,
        .app_wdf_mask, .app_wdf_rdy, .app_rd_data, .app_rd_data_valid);
endmodule
`default_nettype wire
