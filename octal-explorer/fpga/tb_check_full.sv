// =============================================================================
// tb_check_full.sv -- the whole split check: check_top + check_ddr (bridge and
// deep lane) with a core model (200 MHz) and a MIG model (81.25 MHz)
//
// Run with sim_check_full.sh (vectors from gen_check_vectors.py).
//
//   1. prefix G(0 .. PRE-1) through p_v (one value per 4 clocks);
//   2. restart at N0 - LOAD, the load G(N0-LOAD .. N0-1) (comp = 0);
//   3. the core: G(N0), ... one per PCORE clocks, not while check_top.stall or
//      check_ddr.stall_ddr (seen 3 clocks late);
//   4. wait until nothing is pending; then:
//        expected unresolved = heaps of depth >= LIM whose depth exceeds the
//        deep lane's limit min(m/2, PRE-1, m - (N0 - LOAD + 16));
//        none expected: verified must be N0 + HEAPS;
//        some: unres must be their number, unres_first one of them, and
//        verified <= the smallest;
//      and deep_done + unres = the heaps of depth >= LIM; ddr_err = err = 0.
// =============================================================================
`timescale 1ns/1ps
`default_nettype none
module tb_check_full;
    parameter int GS    = 16;
    parameter int NS    = 4;
    parameter int NC    = 2;
    parameter int LIM   = 4096;
    parameter int PCORE = 16;
    parameter int LOAD  = 20627;
    parameter int PRE   = 65536;
    parameter int NMAX  = 1100000;
    parameter int HMAX  = 4096;

    reg clk = 0, uclk = 0;
    always #2.5 clk = ~clk;
    always #6.154 uclk = ~uclk;

    reg rst = 1, urst = 1;
    reg pw_en = 0, restart = 0, ev = 0, comp = 0, p_restart = 0, p_v = 0;
    reg [13:0] pw_a = 0;
    reg [8:0]  pw_v = 0, v = 0, p_val = 0;
    reg [47:0] n_set = 0;
    wire stall, f_v, f_pop, err, sk_busy, stall_ddr, ddr_err;
    wire [47:0] frontier, f_n0, verified, unres_first;
    wire [GS-1:0] f_mask;
    wire [31:0] f_count, pending, unres, pre_len, deep_done;
    wire [26:0] app_addr;
    wire [2:0]  app_cmd;
    wire        app_en, app_wdf_wren, app_wdf_end;
    wire [127:0] app_wdf_data;
    wire [15:0] app_wdf_mask;
    reg         app_rdy = 0, app_wdf_rdy = 0, app_rd_data_valid = 0;
    reg  [127:0] app_rd_data = 0;

    check_top #(.GS(GS), .NS(NS), .NC(NC), .LIM(LIM)) u_top (
        .clk, .pw_en, .pw_a, .pw_v, .restart, .n_set, .ev, .comp, .v, .stall,
        .frontier, .f_v, .f_n0, .f_mask, .f_pop, .f_count, .sk_busy, .err);
    check_ddr #(.GS(GS)) u_ddr (
        .clk, .rst, .restart, .n_set, .ev, .v, .p_restart, .p_v, .p_val,
        .f_v, .f_n0, .f_mask, .f_pop, .f_count, .sk_busy, .frontier,
        .verified, .pending, .unres, .unres_first, .pre_len, .deep_done, .ddr_err, .stall_ddr,
        .uclk, .urst, .app_addr, .app_cmd, .app_en, .app_rdy, .app_wdf_data, .app_wdf_wren,
        .app_wdf_end, .app_wdf_mask, .app_wdf_rdy, .app_rd_data, .app_rd_data_valid);

    // ---- MIG model (as in tb_check_deep.sv) ----
    reg [127:0] mem [longint];
    longint unow = 0, last_ret = 0;
    longint q_t [$], q_a [$];
    longint w_a [$];                       // write commands accepted, waiting for their data
    reg [127:0] wd_q [$];                  // write data accepted, waiting for its command
    always @(posedge uclk) begin
        unow++;
        if (app_en && app_rdy && app_cmd == 3'd0) w_a.push_back(longint'(app_addr >> 3));
        if (app_en && app_rdy && app_cmd == 3'd1) begin
            longint t = unow + 20 + $urandom_range(0, 20);
            if (t <= last_ret) t = last_ret + 1;
            last_ret = t;
            q_t.push_back(t); q_a.push_back(longint'(app_addr >> 3));
        end
        // write data pairs with the write commands in order (as in the MIG); a
        // beat may come before its command (then it waits in wd_q)
        if (app_wdf_wren && app_wdf_rdy) wd_q.push_back(app_wdf_data);
        while (w_a.size() && wd_q.size()) mem[w_a.pop_front()] = wd_q.pop_front();
        app_rd_data_valid <= 0;
        if (q_t.size() && q_t[0] <= unow) begin
            longint a = q_a.pop_front();
            void'(q_t.pop_front());
            app_rd_data_valid <= 1;
            app_rd_data <= mem.exists(a) ? mem[a] : {8{16'h01ff}};
        end
        app_rdy     <= ($urandom_range(0, 99) < 70);
        app_wdf_rdy <= ($urandom_range(0, 99) < 70);
    end

    reg [8:0] G [0:NMAX-1];
    // debug: each deep answer with the heap's depth
    int en [0:HMAX-1], eg [0:HMAX-1], ed [0:HMAX-1];
    int nh = 0;
    // debug: each unresolved answer with the heap's depth
    always @(posedge clk) if (u_ddr.rf_rd && !u_ddr.rf_dout[48]) begin
        $display("unresolved: heap %0d depth %0d", u_ddr.rf_dout[47:0], ed[int'(u_ddr.rf_dout[47:0]) - en[0]]);
    end

    initial begin
        int fd, sent, wait_c, bad, n_deep, n_unres_exp, min_unres;
        longint clocks;
        bit stall_d [3];
        bit unres_exp [0:HMAX-1];
        string dir;
        if (!$value$plusargs("dir=%s", dir)) dir = ".";
        $readmemh({dir, "/g.hex"}, G);
        fd = $fopen({dir, "/expect.txt"}, "r");
        if (fd == 0) $fatal(1, "no expect.txt");
        while (nh < HMAX && $fscanf(fd, "%d %d %d", en[nh], eg[nh], ed[nh]) == 3) nh++;
        $fclose(fd);
        nh -= nh % GS;
        bad = 0;

        repeat (20) @(negedge clk);
        rst = 0;
        repeat (20) @(negedge uclk);
        urst = 0;
        repeat (200) @(negedge clk);           // XPM FIFOs out of reset
        // check_top's prefix (its BRAM) and check_ddr's (DDR2)
        for (int a = 0; a < 16384; a++) begin
            @(negedge clk); pw_en = 1; pw_a = a; pw_v = G[a];
        end
        @(negedge clk); pw_en = 0; p_restart = 1;
        @(negedge clk); p_restart = 0;
        for (int a = 0; a < PRE; a++) begin
            @(negedge clk); p_v = 1; p_val = G[a];
            @(negedge clk); p_v = 0;
            @(negedge clk); @(negedge clk);
        end
        repeat (100) @(negedge clk);
        if (pre_len != PRE) begin $display("ERROR: pre_len %0d", pre_len); bad++; end
        // restart and load
        n_set = en[0] - LOAD; restart = 1;
        @(negedge clk); restart = 0;
        for (int i = en[0] - LOAD; i < en[0]; i++) begin
            ev = 1; comp = 0; v = G[i];
            @(negedge clk);
        end
        ev = 0;
        // the core
        sent = 0; wait_c = 0; clocks = 0;
        for (int i = 0; i < 3; i++) stall_d[i] = 0;
        while (sent < nh) begin
            ev = 0; comp = 0;
            if (!stall_d[2] && ++wait_c >= PCORE) begin
                ev = 1; comp = 1; v = G[en[0] + sent];
                sent++; wait_c = 0;
            end
            stall_d[2] = stall_d[1]; stall_d[1] = stall_d[0]; stall_d[0] = stall || stall_ddr;
            @(negedge clk);
            clocks++;
        end
        ev = 0;
        // drain: everything checked or answered
        for (longint t = 0; t < 64'd50_000_000; t++) begin
            @(negedge clk); clocks++;
            if (frontier == en[0] + nh && pending == 0 && !f_v && !sk_busy && f_count == u_ddr.popped
                && !u_ddr.ex_busy && t > 1000) break;
        end
        repeat (20) @(negedge clk);
        // expectations
        n_deep = 0; n_unres_exp = 0; min_unres = -1;
        for (int k = 0; k < nh; k++) begin
            automatic longint m = en[k] - 1;
            automatic longint lim = m / 2;
            unres_exp[k] = 0;
            if (PRE - 1 < lim) lim = PRE - 1;
            if (m - (en[0] - LOAD + 16) < lim) lim = m - (en[0] - LOAD + 16);
            if (ed[k] >= LIM) begin
                n_deep++;
                if (ed[k] > lim) begin
                    unres_exp[k] = 1; n_unres_exp++;
                    if (min_unres < 0) min_unres = en[k];
                end
            end
        end
        if (deep_done + unres != n_deep) begin $display("ERROR: deep %0d + unres %0d != %0d", deep_done, unres, n_deep); bad++; end
        if (unres != n_unres_exp) begin $display("ERROR: unres %0d, expected %0d", unres, n_unres_exp); bad++; end
        if (n_unres_exp == 0) begin
            if (verified != en[0] + nh) begin $display("ERROR: verified %0d, expected %0d", verified, en[0] + nh); bad++; end
        end else begin
            if (!unres_exp[int'(unres_first) - en[0]]) begin $display("ERROR: unres_first %0d not expected", unres_first); bad++; end
            if (verified > min_unres) begin $display("ERROR: verified %0d beyond unresolved %0d", verified, min_unres); bad++; end
        end
        if (err || ddr_err) begin $display("ERROR: err %0d ddr_err %0d", err, ddr_err); bad++; end
        $display("full: %0d heaps from %0d (NS %0d, NC %0d, LIM %0d, load %0d, prefix %0d): deep %0d (settled %0d, unresolved %0d, expected %0d), verified %0d, %0d clocks, errors %0d",
                 nh, en[0], NS, NC, LIM, LOAD, PRE, n_deep, deep_done, unres, n_unres_exp, verified, clocks, bad);
        if (bad == 0) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
`default_nettype wire
