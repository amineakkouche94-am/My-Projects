-- =============================================================================
-- filter_pkg.vhd  --  global parameters, coefficient set and DA look-up table
-- Constants and LUT values are
-- taken from Listing 1 of the project report (ENP); build_lut() is an addition
-- that recomputes the table from the coefficients so the testbench can prove
-- the hand-written table is consistent.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package filter_pkg is
  constant K         : positive := 4;            -- number of filter taps
  constant B         : positive := 6;            -- input word width (two's complement)
  constant ACC_WIDTH : positive := 18;           -- accumulator / output width
  constant COEF_W    : positive := 8;            -- coefficient width (signed)
  constant BAUD_RATE : positive := 115_200;
  constant CLK_FREQ  : positive := 100_000_000;  -- Basys3 on-board oscillator

  type coef_array_t is array (0 to K - 1) of integer range -(2**(COEF_W - 1)) to 2**(COEF_W - 1) - 1;
  constant COEFS : coef_array_t := (33, 85, -11, -19);   -- A0..A3, nominal scale 1/128

  subtype sample_t is signed(B - 1 downto 0);
  subtype acc_t    is signed(ACC_WIDTH - 1 downto 0);
  type lut_array_t is array (0 to 2**K - 1) of acc_t;

  -- Address bit k selects coefficient A_k (bit 0 = newest sample).
  constant LUT_CONTENT : lut_array_t := (
     0 => to_signed(  0, ACC_WIDTH),   -- 0000
     1 => to_signed( 33, ACC_WIDTH),   -- 0001 : A0
     2 => to_signed( 85, ACC_WIDTH),   -- 0010 : A1
     3 => to_signed(118, ACC_WIDTH),   -- 0011 : A0+A1
     4 => to_signed(-11, ACC_WIDTH),   -- 0100 : A2
     5 => to_signed( 22, ACC_WIDTH),   -- 0101 : A0+A2
     6 => to_signed( 74, ACC_WIDTH),   -- 0110 : A1+A2
     7 => to_signed(107, ACC_WIDTH),   -- 0111 : A0+A1+A2
     8 => to_signed(-19, ACC_WIDTH),   -- 1000 : A3
     9 => to_signed( 14, ACC_WIDTH),   -- 1001 : A0+A3
    10 => to_signed( 66, ACC_WIDTH),   -- 1010 : A1+A3
    11 => to_signed( 99, ACC_WIDTH),   -- 1011 : A0+A1+A3
    12 => to_signed(-30, ACC_WIDTH),   -- 1100 : A2+A3
    13 => to_signed(  3, ACC_WIDTH),   -- 1101 : A0+A2+A3
    14 => to_signed( 55, ACC_WIDTH),   -- 1110 : A1+A2+A3
    15 => to_signed( 88, ACC_WIDTH));  -- 1111 : A0+A1+A2+A3

  function build_lut(c : coef_array_t) return lut_array_t;
end package filter_pkg;

package body filter_pkg is
  function build_lut(c : coef_array_t) return lut_array_t is
    variable t : lut_array_t;
    variable s : integer;
  begin
    for a in 0 to 2**K - 1 loop
      s := 0;
      for tap in 0 to K - 1 loop
        if ((a / 2**tap) mod 2) = 1 then
          s := s + c(tap);
        end if;
      end loop;
      t(a) := to_signed(s, ACC_WIDTH);
    end loop;
    return t;
  end function build_lut;
end package body filter_pkg;
