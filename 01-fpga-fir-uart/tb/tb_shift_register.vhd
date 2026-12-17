-- tb_shift_register.vhd -- bit-serial behaviour of one tap for all 64 sample values
-- After a load, bit_out must present bits 0,1,...,B-1 on successive shifts and then
-- keep presenting the sign bit (arithmetic shift), while data_out keeps the sample.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity tb_shift_register is end entity;

architecture sim of tb_shift_register is
  signal clk : std_logic := '0';
  signal rst, load, shift : std_logic := '0';
  signal din, dout : std_logic_vector(B - 1 downto 0) := (others => '0');
  signal bo : std_logic;
  signal running : boolean := true;
begin
  clk <= not clk after 5 ns when running;
  dut : entity work.shift_register generic map (W => B)
    port map (clk => clk, rst => rst, load => load, shift => shift, data_in => din, data_out => dout, bit_out => bo);

  process
    variable errs : natural := 0;
    variable v    : std_logic_vector(B - 1 downto 0);
  begin
    rst <= '1'; wait until rising_edge(clk); rst <= '0';
    for x in -(2**(B - 1)) to 2**(B - 1) - 1 loop
      v := std_logic_vector(to_signed(x, B));
      din <= v; load <= '1'; wait until rising_edge(clk); load <= '0';
      wait for 1 ns;
      for bi in 0 to B + 1 loop                          -- two extra shifts test sign extension
        if bo /= v(minimum(bi, B - 1)) then
          report "bit_out mismatch x=" & integer'image(x) & " b=" & integer'image(bi) severity error;
          errs := errs + 1;
        end if;
        if dout /= v then
          report "data_out changed during shifting, x=" & integer'image(x) severity error;
          errs := errs + 1;
        end if;
        shift <= '1'; wait until rising_edge(clk); shift <= '0'; wait for 1 ns;
      end loop;
    end loop;
    -- synchronous reset clears both copies
    rst <= '1'; wait until rising_edge(clk); rst <= '0'; wait for 1 ns;
    if dout /= (dout'range => '0') or bo /= '0' then
      report "reset did not clear the register" severity error; errs := errs + 1;
    end if;
    assert errs = 0 report "TB_FAIL tb_shift_register errors=" & integer'image(errs) severity failure;
    report "TB_PASS tb_shift_register: 64 values x 8 shift steps, sign extension and reset verified";
    running <= false;
    std.env.finish;
  end process;
end architecture;
