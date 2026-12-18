# GTKWave view: the 30 Hz + 400 Hz two-tone sequence, input and filtered output as analog traces.
set s top.tb_da_processor
gtkwave::addSignalsFromList [list $s.clk $s.dut.rst $s.done "$s.x_in\[5:0\]" "$s.y\[17:0\]"]
foreach sig [list "$s.x_in\[5:0\]" "$s.y\[17:0\]"] {
  gtkwave::/Edit/UnHighlight_All
  gtkwave::highlightSignalsFromList [list $sig]
  gtkwave::/Edit/Data_Format/Signed_Decimal
  gtkwave::/Edit/Data_Format/Analog/Step
  for {set i 0} {$i < 9} {incr i} { gtkwave::/Edit/Insert_Analog_Height_Extension }
}
gtkwave::/Edit/UnHighlight_All
gtkwave::forceOpenTreeNode top.tb_da_processor
gtkwave::forceOpenTreeNode top.tb_da_processor.dut
gtkwave::setFromEntry 8200ns
gtkwave::setToEntry 42400ns
gtkwave::/Time/Zoom/Zoom_Best_Fit
