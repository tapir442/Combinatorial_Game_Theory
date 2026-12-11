## Extra constraints for the SPLIT_CHECK build (build_check.tcl), on top of nexys_a7.xdc
## and the DDR2 controller's own constraints (pins, clocks; they come with the IP).
##
## Clock crossings between the core clock (200 MHz) and the MIG's user clock
## (81.25 MHz) are XPM FIFOs, which bring their own constraints, except these
## quasi-static values (check_ddr.sv): n_lo changes only at a restart and
## pre_len only while the prefix loads, both while the deep lane is idle; and
## the calibration flag, which is only shown (LED, 'V').
set_false_path -to [get_cells -hier -filter {NAME =~ *u_ddr/n_lo_s1_reg*}]
set_false_path -to [get_cells -hier -filter {NAME =~ *u_ddr/pl_s1_reg*}]
set_false_path -to [get_cells -hier -filter {NAME =~ calib_s_reg[0]}]
