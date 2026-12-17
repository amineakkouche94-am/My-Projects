-- =============================================================================
-- lut_da.vhd  --  combinational DA ROM, 2^K entries of ACC_WIDTH bits
-- Design reference: described in report section 4.2.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity lut_da is
  port (
    addr   : in  std_logic_vector(K - 1 downto 0);
    sp_out : out acc_t);
end entity lut_da;

architecture rtl of lut_da is
begin
  sp_out <= LUT_CONTENT(to_integer(unsigned(addr)));
end architecture rtl;
