// =============================================================================
// demod.sv -- demodulation of the computed values at NCH fixed frequencies
//
// Model and table: demod_model.py (bit-exact); test: tb_demod.sv (sim_demod.sh).
//
// For every computed value G(n) (v_valid, at least 8 clocks apart) and channel k:
//     x = G(n) - MEAN,   (c, ms) = TABLE[P_k[47:36]]   (cos and -sin, 18 bits)
//     S1_k += x (c + j ms)        48-bit complex
//     S2_k += S1_k (updated)      64-bit complex:  S2 = sum_j (H - j) z_j
//     P_k  += W_k                 48-bit phase (the host loads P_k = n W_k + 2^35)
// After the value at sub-block position H - 1 (H = 2^HLOG) the sums of all
// channels go to a snapshot, rec_ready rises, and the sums restart from 0.  The
// host reads the snapshot (rd_ch -> rd_data) and acknowledges (rec_ack).  If the
// next sub-block completes before that, rec_ovf rises (sticky until cfg_start).
//
// NL lanes of NCH/NL channels each; a lane does one channel per clock, so one
// value takes NCH/NL clocks (6 for 12 channels in 2 lanes).  Per lane: 2 DSPs
// (x*c, x*ms), the table shared by the lanes (one BRAM port each), the per-channel
// state (phase, word, sums, snapshot) in LUT-RAM.  Pipeline of a channel:
//   s0 issue, read P/W | s1 P+W, table address | s2 table read | s3 write P |
//   s3 DSP inputs | s4 multiply | s5 product | s6 read S1/S2 | s7 S1 + product |
//   s8 S2 + S1 | s9 write S1, S2 (and the snapshot after the last value)
// A channel's sums are read in s6 and written in s9, so the same channel of the
// next value (>= 8 clocks later) sees them.
//
// Configuration (only while no values arrive): cfg_we writes W and P of channel
// cfg_ch; cfg_start restarts: sub-block position cfg_j, sums 0, sequence 0, on.
// =============================================================================
`default_nettype none
module demod #(
    parameter int    NCH   = 12,
    parameter int    NL    = 2,
    parameter int    HLOG  = 18,
    parameter int    MEAN  = 114,
    parameter string TABLE = "demod_table.hex"
) (
    input  wire               clk,
    input  wire               rst,
    // ---- configuration ----
    input  wire               cfg_we,
    input  wire [3:0]         cfg_ch,
    input  wire [47:0]        cfg_w,
    input  wire [47:0]        cfg_p,
    input  wire               cfg_start,
    input  wire               cfg_on,
    input  wire [HLOG-1:0]    cfg_j,
    // ---- values ----
    input  wire               v_valid,
    input  wire [8:0]         v,
    // ---- records ----
    output reg                rec_ready = 1'b0,
    output reg  [31:0]        rec_seq = 0,
    output reg                rec_ovf = 1'b0,
    input  wire [3:0]         rd_ch,
    output wire [223:0]       rd_data,     // {S2im, S2re, S1im, S1re}
    input  wire               rec_ack,
    output reg                on = 1'b0
);
    localparam int CPL = NCH / NL;         // channels per lane
    localparam int KB  = $clog2(CPL);

    // ---- table: 4096 x {cos, -sin} ----
    (* rom_style = "block" *) reg [35:0] rom [0:4095];
    initial $readmemh(TABLE, rom);

    // ---- value intake and sequencing ----
    reg  [HLOG-1:0]   j = 0;
    reg  [31:0]       seq = 0;
    reg  [KB:0]       iss_left = 0;        // channels still to issue for the current value
    reg  [KB-1:0]     iss_k = 0;
    reg signed [9:0]  x_cur = 0;
    reg               last_cur = 1'b0;
    always @(posedge clk) begin
        if (rst || cfg_start) begin
            iss_left <= 0;
            j        <= cfg_j;
        end else if (v_valid && on) begin
            x_cur    <= $signed({1'b0, v}) - 10'(MEAN);
            last_cur <= (j == {HLOG{1'b1}});
            j        <= j + 1'b1;
            iss_left <= (KB+1)'(CPL);
            iss_k    <= 0;
        end else if (iss_left != 0) begin
            iss_left <= iss_left - 1'b1;
            iss_k    <= iss_k + 1'b1;
        end
    end
    wire iss = iss_left != 0;

    // ---- lanes ----
    wire [NL-1:0] lane_done;
    wire [223:0]  lane_rd [0:NL-1];
    for (genvar l = 0; l < NL; l++) begin : ln
        reg [47:0]  ph  [0:CPL-1];
        reg [47:0]  wd  [0:CPL-1];
        reg [47:0]  s1r [0:CPL-1], s1i [0:CPL-1];
        reg [63:0]  s2r [0:CPL-1], s2i [0:CPL-1];
        reg [223:0] snap [0:CPL-1];
        reg [CPL-1:0] fresh = '1;          // sums of this channel are 0 (after start / a record)

        // pipeline registers: valid, channel, x, last
        reg          pv [1:9];
        reg [KB-1:0] pk [1:9];
        reg          pl [1:9];
        reg signed [9:0] px [1:3];
        initial for (int s = 1; s <= 9; s++) begin pv[s] = 1'b0; pk[s] = '0; pl[s] = 1'b0; end

        reg [47:0] ph1, w1, ph2;
        reg          cf_hit = 1'b0, wr_v = 1'b0, wr_c = 1'b0;
        reg [KB-1:0] cf_a, wr_a;
        reg [47:0]   cf_p, cf_w, wr_p, wr_w;
        reg [11:0] a2;
        reg [35:0] rom3;
        (* use_dsp = "yes" *) reg signed [9:0]  dx4;
        (* use_dsp = "yes" *) reg signed [17:0] dc4, ds4;
        (* use_dsp = "yes" *) reg signed [27:0] m5c, m5s, p6c, p6s;
        reg signed [27:0] p7c, p7s;
        reg signed [47:0] r7c, r7s, a8c, a8s, a9c, a9s;
        reg signed [63:0] q7c, q7s, q8c, q8s, b9c, b9s;
        reg               f7;

        always @(posedge clk) begin
            // s0 -> s1: issue, read phase and word
            pv[1] <= iss; pk[1] <= iss_k; pl[1] <= last_cur; px[1] <= x_cur;
            ph1 <= ph[iss_k];
            w1  <= wd[iss_k];
            // s1 -> s2: next phase, table address (P[47:36])
            pv[2] <= pv[1]; pk[2] <= pk[1]; pl[2] <= pl[1]; px[2] <= px[1];
            ph2 <= ph1 + w1;
            a2  <= ph1[47:36];
            // s2: the phase write (or a configuration write), registered; table read
            cf_hit <= cfg_we && cfg_ch >= 4'(l * CPL) && cfg_ch < 4'((l + 1) * CPL);
            cf_a   <= KB'(cfg_ch - 4'(l * CPL));
            cf_p   <= cfg_p;
            cf_w   <= cfg_w;
            wr_v <= cf_hit || pv[2];
            wr_c <= cf_hit;
            wr_a <= cf_hit ? cf_a : pk[2];
            wr_p <= cf_hit ? cf_p : ph2;
            wr_w <= cf_w;
            // s3: write (the same channel is read again >= 8 clocks after s0)
            if (wr_v) ph[wr_a] <= wr_p;
            if (wr_c) wd[wr_a] <= wr_w;
            pv[3] <= pv[2]; pk[3] <= pk[2]; pl[3] <= pl[2]; px[3] <= px[2];
            rom3 <= rom[a2];
            // s3 -> s4: DSP inputs
            pv[4] <= pv[3]; pk[4] <= pk[3]; pl[4] <= pl[3];
            dx4 <= px[3];
            dc4 <= rom3[35:18];
            ds4 <= rom3[17:0];
            // s4 -> s5 -> s6: multiply, product register
            pv[5] <= pv[4]; pk[5] <= pk[4]; pl[5] <= pl[4];
            m5c <= dx4 * dc4;
            m5s <= dx4 * ds4;
            pv[6] <= pv[5]; pk[6] <= pk[5]; pl[6] <= pl[5];
            p6c <= m5c;
            p6s <= m5s;
            // s6 -> s7: read the sums
            pv[7] <= pv[6]; pk[7] <= pk[6]; pl[7] <= pl[6];
            r7c <= s1r[pk[6]]; r7s <= s1i[pk[6]];
            q7c <= s2r[pk[6]]; q7s <= s2i[pk[6]];
            f7  <= fresh[pk[6]];
            p7c <= p6c; p7s <= p6s;
            // s7 -> s8: S1 + product
            pv[8] <= pv[7]; pk[8] <= pk[7]; pl[8] <= pl[7];
            a8c <= (f7 ? 48'sd0 : r7c) + 48'(p7c);
            a8s <= (f7 ? 48'sd0 : r7s) + 48'(p7s);
            q8c <= f7 ? 64'sd0 : q7c;
            q8s <= f7 ? 64'sd0 : q7s;
            // s8 -> s9: S2 + S1
            pv[9] <= pv[8]; pk[9] <= pk[8]; pl[9] <= pl[8];
            a9c <= a8c; a9s <= a8s;
            b9c <= q8c + 64'(a8c);
            b9s <= q8s + 64'(a8s);
            // s9: write back; after the sub-block's last value, the snapshot
            if (pv[9]) begin
                s1r[pk[9]] <= a9c; s1i[pk[9]] <= a9s;
                s2r[pk[9]] <= b9c; s2i[pk[9]] <= b9s;
                if (pl[9]) snap[pk[9]] <= {b9s, b9c, a9s, a9c};
            end
            if (rst || cfg_start) fresh <= '1;
            else if (pv[9]) fresh[pk[9]] <= pl[9];
            if (rst || cfg_start) for (int s = 1; s <= 9; s++) pv[s] <= 1'b0;
        end
        assign lane_done[l] = pv[9] && pl[9] && pk[9] == KB'(CPL - 1);
        assign lane_rd[l] = snap[rd_ch - 4'(l * CPL)];
    end

    assign rd_data = lane_rd[rd_ch / 4'(CPL)];

    // ---- records ----
    always @(posedge clk) begin
        if (rst || cfg_start) begin
            rec_ready <= 1'b0;
            rec_ovf   <= 1'b0;
            seq       <= 0;
            on        <= cfg_start ? cfg_on : 1'b0;
        end else begin
            if (rec_ack) rec_ready <= 1'b0;
            if (lane_done[0]) begin                    // all lanes finish in the same clock
                if (rec_ready && !rec_ack) rec_ovf <= 1'b1;
                rec_ready <= 1'b1;
                rec_seq   <= seq;
                seq       <= seq + 1;
            end
        end
    end
endmodule
`default_nettype wire
