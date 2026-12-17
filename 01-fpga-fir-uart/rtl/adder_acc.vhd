-- =============================================================================
-- adder_acc.vhd  --  ACC_WIDTH-bit shift-accumulate unit
-- Architecture body follows Listing 3 of the report
-- (priority: rst, init_s, add_en, sub_en, shr). Entity declaration added.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity adder_acc is
  port (
    clk    : in  std_logic;
    rst    : in  std_logic;
    init_s : in  std_logic;
    add_en : in  std_logic;
    sub_en : in  std_logic;
    shr    : in  std_logic;
    sp_in  : in  acc_t;
    s_out  : out acc_t);
end entity adder_acc;

architecture rtl of adder_acc is
  signal s : acc_t := (others => '0');
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        s <= (others => '0');
      elsif init_s = '1' then
        s <= (others => '0');
      elsif add_en = '1' then
        s <= s + sp_in;
      elsif sub_en = '1' then
        s <= s - sp_in;                 -- sign-bit plane
      elsif shr = '1' then
        s <= shift_right(s, 1);         -- arithmetic shift (numeric_std, signed)
      end if;
    end if;
  end process;
  s_out <= s;
end architecture rtl;
