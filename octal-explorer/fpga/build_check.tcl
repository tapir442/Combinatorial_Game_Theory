# =============================================================================
# build_check.tcl -- bitstream of the board design WITH the split check
# (nexys_a7_top with SPLIT_CHECK: folded core, check_top, check_ddr, DDR2 MIG)
#
#   cd fpga && vivado -mode batch -nojournal -source build_check.tcl \
#        [-tclargs FOLD NS [synth]]          (defaults 16 9)
#
# FOLD: fold of the speculation core (gen_folded.py); NS: check groups per cluster
# (2 clusters of 16 lanes each).  "synth" stops after synthesis (utilization only).
#
# Non-project flow in memory: it does not touch vivado/ (the long run's project).
# Output in build/check-p<FOLD>-ns<NS>/: utilization and timing reports, the
# bitstream nexys_a7_top_check.bit (only when timing is met), build.log.
# =============================================================================
set fold [expr {[llength $argv] > 0 ? [lindex $argv 0] : 16}]
set ns   [expr {[llength $argv] > 1 ? [lindex $argv 1] : 9}]
set only_synth [expr {[lsearch $argv synth] >= 0}]
set nocheck    [expr {[lsearch $argv nocheck] >= 0}]   ;# the same flow without SPLIT_CHECK (comparison)

set here  [file dirname [file normalize [info script]]]
set out   "$here/build/check-p$fold-ns$ns[expr {$nocheck ? "-nocheck" : ""}]"
set gen   "$out/gen"
set octal [file normalize "$here/../octal"]
file delete -force $out
file mkdir $gen "$out/ip"
set_param general.maxThreads 8

proc run {args} { puts [exec env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH {*}$args] }
run $octal .6 -n 100000 -p --rare -q > "$gen/values-table.txt"
run /usr/bin/python3 "$here/gen_folded.py" --values "$gen/values-table.txt" --fold $fold -o $gen
run /usr/bin/python3 "$here/demod_model.py" table "$gen/demod_table.hex"

create_project -in_memory -part xc7a100tcsg324-1
set_property target_language Verilog [current_project]

# DDR2 controller (as in synth_mig.tcl)
create_ip -name mig_7series -vendor xilinx.com -library ip -module_name ddr2_mig -dir "$out/ip"
file copy -force "$here/ddr2_mig.prj" "$out/ip/ddr2_mig/ddr2_mig.prj"
set_property CONFIG.XML_INPUT_FILE ddr2_mig.prj [get_ips ddr2_mig]
generate_target all [get_ips ddr2_mig]
synth_ip [get_ips ddr2_mig]

read_verilog -sv [list "$gen/officers_folded.sv" \
    "$here/ffs256.sv" "$here/uart.sv" "$here/window_fp.sv" "$here/demod.sv" \
    "$here/check_pkg.sv" "$here/check_group_lr.sv" "$here/check_stream.sv" "$here/check_cluster.sv" \
    "$here/check_top.sv" "$here/check_deep.sv" "$here/check_ddr.sv" "$here/nexys_a7_top.sv"]
read_mem "$gen/demod_table.hex"
read_xdc "$here/nexys_a7.xdc"
read_xdc "$here/check.xdc"

set defs [expr {$nocheck ? {} : [list -verilog_define SPLIT_CHECK -verilog_define CHECK_NS=$ns]}]
synth_design -top nexys_a7_top -part xc7a100tcsg324-1 -include_dirs $gen {*}$defs
report_utilization -file "$out/synth_util.rpt"
report_utilization -hierarchical -hierarchical_depth 2 -file "$out/synth_util_hier.rpt"
if {$only_synth} { puts "SYNTH DONE $out"; exit 0 }

opt_design
place_design
phys_opt_design
route_design
report_utilization -file "$out/impl_util.rpt"
report_timing_summary -max_paths 10 -file "$out/impl_timing.rpt"
report_clock_interaction -file "$out/clock_interaction.rpt"
report_cdc -file "$out/cdc.rpt"
set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]
puts "TIMING fold $fold ns $ns: WNS $wns WHS $whs"
if {$wns < 0 || $whs < 0} {
    write_checkpoint -force "$out/routed.dcp"
    puts "BUILD FAILED: timing not met; see $out/impl_timing.rpt (checkpoint routed.dcp kept)"
    exit 1
}
write_bitstream -force "$out/nexys_a7_top_check.bit"
puts "BITSTREAM $out/nexys_a7_top_check.bit"
