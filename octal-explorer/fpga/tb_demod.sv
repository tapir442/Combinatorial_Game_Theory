// tb_demod.sv -- demod.sv against demod_model.py (vectors: demod_model.py vectors DIR ...)
//   +dir=DIR  g.hex (values), cfg.hex (j0, then W P per channel), table.hex, expect.hex
// Values come every 8..11 clocks (random); each record is read channel by channel
// and compared with expect.hex.  A short pause between records checks that late
// reads still see the right snapshot.
`timescale 1ns/1ps
`default_nettype none
module tb_demod;
    parameter int HLOG  = 8;
    parameter int COUNT = 3000;
    parameter int NCH   = 12;
    reg clk = 0;
    always #2.5 clk = ~clk;
    reg rst = 1;
    reg cfg_we = 0, cfg_start = 0, v_valid = 0, rec_ack = 0;
    reg [3:0] cfg_ch = 0, rd_ch = 0;
    reg [47:0] cfg_w = 0, cfg_p = 0;
    reg [HLOG-1:0] cfg_j = 0;
    reg [8:0] v = 0;
    wire rec_ready, rec_ovf, on;
    wire [31:0] rec_seq;
    wire [223:0] rd_data;

    demod #(.NCH(NCH), .HLOG(HLOG), .TABLE("table.hex")) dut (
        .clk, .rst, .cfg_we, .cfg_ch, .cfg_w, .cfg_p, .cfg_start, .cfg_on(1'b1), .cfg_j,
        .v_valid, .v, .rec_ready, .rec_seq, .rec_ovf, .rd_ch, .rd_data, .rec_ack, .on);

    reg [8:0]   G [0:COUNT-1];
    reg [47:0]  W [0:NCH-1], P [0:NCH-1];
    reg [31:0]  e_seq [0:4095];
    reg [47:0]  e1r [0:4095], e1i [0:4095];
    reg [63:0]  e2r [0:4095], e2i [0:4095];
    int ne = 0, nrec = 0, bad = 0;

    // reader: on each record, compare all channels, then acknowledge
    initial begin
        forever begin
            @(negedge clk);
            if (rec_ready) begin
                repeat ($urandom_range(0, 40)) @(negedge clk);
                for (int c = 0; c < NCH; c++) begin
                    int e;
                    rd_ch = c;
                    #1;
                    e = nrec * NCH + c;
                    if (rec_seq != e_seq[e] || rd_data != {e2i[e], e2r[e], e1i[e], e1r[e]}) begin
                        if (bad < 10)
                            $display("ERROR record %0d ch %0d: seq %0d/%0d got %h exp %h", nrec, c, rec_seq,
                                     e_seq[e], rd_data, {e2i[e], e2r[e], e1i[e], e1r[e]});
                        bad++;
                    end
                    @(negedge clk);
                end
                rec_ack = 1; @(negedge clk); rec_ack = 0;
                nrec++;
            end
        end
    end

    initial begin
        int fd, j0;
        string dir;
        if (!$value$plusargs("dir=%s", dir)) dir = ".";
        $readmemh({dir, "/g.hex"}, G);
        fd = $fopen({dir, "/cfg.hex"}, "r");
        if ($fscanf(fd, "%h", j0) != 1) $fatal(1, "cfg.hex");
        for (int c = 0; c < NCH; c++) if ($fscanf(fd, "%h %h", W[c], P[c]) != 2) $fatal(1, "cfg.hex");
        $fclose(fd);
        fd = $fopen({dir, "/expect.hex"}, "r");
        while ($fscanf(fd, "%h %h %h %h %h", e_seq[ne], e1r[ne], e1i[ne], e2r[ne], e2i[ne]) == 5) ne++;
        $fclose(fd);
        repeat (5) @(negedge clk);
        rst = 0;
        for (int c = 0; c < NCH; c++) begin
            @(negedge clk); cfg_we = 1; cfg_ch = c; cfg_w = W[c]; cfg_p = P[c];
        end
        @(negedge clk); cfg_we = 0; cfg_start = 1; cfg_j = j0;
        @(negedge clk); cfg_start = 0;
        for (int i = 0; i < COUNT; i++) begin
            @(negedge clk); v_valid = 1; v = G[i];
            @(negedge clk); v_valid = 0;
            repeat (6 + $urandom_range(0, 3)) @(negedge clk);
        end
        repeat (300) @(negedge clk);
        if (nrec * NCH != ne) begin $display("ERROR: %0d records, expected %0d", nrec, ne / NCH); bad++; end
        if (rec_ovf) begin $display("ERROR: overflow"); bad++; end
        $display("demod: %0d values, %0d records x %0d channels, %0d errors", COUNT, nrec, NCH, bad);
        if (bad) $display("FAIL"); else $display("PASS");
        $finish;
    end
endmodule
`default_nettype wire
