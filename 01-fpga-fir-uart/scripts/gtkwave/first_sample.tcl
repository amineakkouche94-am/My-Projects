# GTKWave view: DA core computing the first sample after reset (x = +31 -> y = 31 after 16 cycles).
set sigs [list top.tb_da_processor.clk top.tb_da_processor.dut.rst top.tb_da_processor.dut.start \
  top.tb_da_processor.dut.u_cu.state top.tb_da_processor.dut.load top.tb_da_processor.dut.init_s \
  top.tb_da_processor.dut.add_en top.tb_da_processor.dut.sub_en top.tb_da_processor.dut.shr \
  top.tb_da_processor.dut.zm top.tb_da_processor.dut.dsp top.tb_da_processor.x_in \
  top.tb_da_processor.dut.u_dp.lut_addr top.tb_da_processor.dut.u_dp.sp top.tb_da_processor.dut.u_dp.s \
  top.tb_da_processor.y top.tb_da_processor.dut.ready top.tb_da_processor.done]
gtkwave::addSignalsFromList $sigs
gtkwave::highlightSignalsFromList [list {top.tb_da_processor.x_in[5:0]} {top.tb_da_processor.dut.u_dp.sp[17:0]} {top.tb_da_processor.dut.u_dp.s[17:0]} {top.tb_da_processor.y[17:0]}]
gtkwave::/Edit/Data_Format/Signed_Decimal
gtkwave::/Edit/UnHighlight_All
gtkwave::highlightSignalsFromList [list {top.tb_da_processor.dut.u_dp.lut_addr[3:0]}]
gtkwave::/Edit/Data_Format/Binary
gtkwave::/Edit/UnHighlight_All
gtkwave::setFromEntry 0ns
gtkwave::setToEntry 350ns
gtkwave::/Time/Zoom/Zoom_Best_Fit
gtkwave::setMarker 175ns
gtkwave::forceOpenTreeNode top.tb_da_processor
gtkwave::forceOpenTreeNode top.tb_da_processor.dut
