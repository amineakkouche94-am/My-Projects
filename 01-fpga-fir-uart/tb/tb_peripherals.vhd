-- tb_peripherals.vhd -- seven-segment decoder/multiplexer, PWM duty cycle, VGA timing
-- and VGA trace position. Expected values come from tables written independently
-- of the RTL (segment letters, VESA 640x480@60 timing numbers).
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity tb_peripherals is end entity;

architecture sim of tb_peripherals is
  signal clk : std_logic := '0';
  signal rst : std_logic := '1';
  signal running : boolean := true;
  -- seven segment
  signal value : std_logic_vector(15 downto 0) := x"3210";
  signal seg : std_logic_vector(6 downto 0);
  signal an  : std_logic_vector(3 downto 0);
  -- pwm
  signal duty : unsigned(7 downto 0) := (others => '0');
  signal pwm  : std_logic;
  -- vga
  signal pix_ce, new_y, hs, vs : std_logic := '0';
  signal y_in : acc_t := (others => '0');
  signal red, green, blue : std_logic_vector(3 downto 0);
  signal vga_done : boolean := false;
  signal vga_errs : natural := 0;

  -- segments lit for each hex digit (letters a..g), independent of the RTL table
  type str_arr is array (0 to 15) of string(1 to 7);
  constant LIT : str_arr := ("abcdef ", "bc     ", "abdeg  ", "abcdg  ", "bcfg   ", "acdfg  ",
                             "acdefg ", "abc    ", "abcdefg", "abcdfg ", "abcefg ", "cdefg  ",
                             "adef   ", "bcdeg  ", "adefg  ", "aefg   ");
  function expected_seg(d : natural) return std_logic_vector is
    variable v : std_logic_vector(6 downto 0) := (others => '1');   -- active low, bit0 = a
  begin
    for i in LIT(d)'range loop
      if LIT(d)(i) /= ' ' then
        v(character'pos(LIT(d)(i)) - character'pos('a')) := '0';
      end if;
    end loop;
    return v;
  end function;
begin
  clk <= not clk after 5 ns when running;

  u_seg : entity work.seven_seg generic map (REFRESH_BITS => 4)
    port map (clk => clk, rst => rst, value => value, seg => seg, an => an);
  u_pwm : entity work.pwm_output generic map (PRESCALE => 4)
    port map (clk => clk, rst => rst, duty => duty, pwm => pwm);
  u_div : entity work.clock_div generic map (DIV => 4)
    port map (clk => clk, rst => rst, ce => pix_ce);
  u_vga : entity work.vga_controller
    port map (clk => clk, rst => rst, pix_ce => pix_ce, new_y => new_y, y_in => y_in,
              hsync => hs, vsync => vs, red => red, green => green, blue => blue);

  -- VGA checker: mirrors the pixel coordinates in lock step with pix_ce
  vga_chk : process
    variable h, v : natural := 0;
    variable ch, cv : natural;
    variable frames : natural := 0;
    variable hs_low, vs_low_lines, trace_hits, trace_220 : natural := 0;
    variable e : natural := 0;
  begin
    wait until rst = '0';
    loop
      wait until rising_edge(clk);
      if pix_ce = '1' then
        ch := h; cv := v;
        if h = 799 then h := 0; if v = 524 then v := 0; else v := v + 1; end if; else h := h + 1; end if;
        wait until falling_edge(clk);
        -- hsync low for h in [656, 752), vsync low for lines [490, 492)
        if (hs = '0') /= (ch >= 656 and ch < 752) then e := e + 1; end if;
        if (vs = '0') /= (cv >= 490 and cv < 492) then e := e + 1; end if;
        if (ch >= 640 or cv >= 480) and (red /= x"0" or green /= x"0" or blue /= x"0") then e := e + 1; end if;
        if green = x"F" then
          trace_hits := trace_hits + 1;
          if cv = 220 then
            trace_220 := trace_220 + 1;
            if ch < 636 then e := e + 1; end if;     -- newest sample is drawn at the right edge
          elsif cv /= 240 then
            e := e + 1;
          end if;
        end if;
        if ch = 799 and cv = 524 then
          frames := frames + 1;
          if frames = 2 then exit; end if;            -- second frame contains the pushed sample
          trace_hits := 0; trace_220 := 0;
        end if;
      end if;
    end loop;
    report "VGA frame2: trace pixels=" & integer'image(trace_hits) & " on row 220=" & integer'image(trace_220) &
           " timing/blanking errors=" & integer'image(e);
    if trace_hits /= 640 or trace_220 /= 4 then e := e + 1; end if;
    vga_errs <= e;
    vga_done <= true;
    wait;
  end process;

  stim : process
    variable errs : natural := 0;
    variable hi : natural;
    type dv_t is array (natural range <>) of natural;
    constant DUTIES : dv_t := (0, 1, 54, 128, 200, 255);
    type val_t is array (0 to 3) of std_logic_vector(15 downto 0);
    constant VALS : val_t := (x"3210", x"7654", x"BA98", x"FEDC");
    variable dig : natural;
  begin
    wait for 25 ns; rst <= '0';
    -- push one VGA sample (y = 40 -> row 240 - 20 = 220) during the first frame
    wait until rising_edge(clk); wait until falling_edge(clk);
    y_in <= to_signed(40, ACC_WIDTH); new_y <= '1';
    wait until falling_edge(clk); new_y <= '0';

    -- seven-segment: every digit position and every hex value
    for vi in VALS'range loop
      value <= VALS(vi);
      for c in 0 to 63 loop
        wait until falling_edge(clk);
        case an is
          when "1110" => dig := to_integer(unsigned(VALS(vi)(3 downto 0)));
          when "1101" => dig := to_integer(unsigned(VALS(vi)(7 downto 4)));
          when "1011" => dig := to_integer(unsigned(VALS(vi)(11 downto 8)));
          when "0111" => dig := to_integer(unsigned(VALS(vi)(15 downto 12)));
          when others => errs := errs + 1; dig := 0;
        end case;
        if seg /= expected_seg(dig) then
          errs := errs + 1;
          report "seg mismatch value=" & to_hstring(VALS(vi)) & " an=" & to_string(an) severity error;
        end if;
      end loop;
    end loop;
    report "CHECK seven_seg: 16 hex glyphs x 4 anodes, errors=" & integer'image(errs);

    -- PWM: high time over one 1024-cycle period must equal 4 * duty
    for di in DUTIES'range loop
      duty <= to_unsigned(DUTIES(di), 8);
      wait for 20 us;                               -- settle (>1 period)
      hi := 0;
      for c in 0 to 1023 loop
        wait until rising_edge(clk);
        if pwm = '1' then hi := hi + 1; end if;
      end loop;
      report "CHECK pwm duty=" & integer'image(DUTIES(di)) & " high_cycles=" & integer'image(hi) &
             " expected=" & integer'image(4 * DUTIES(di));
      if hi /= 4 * DUTIES(di) then errs := errs + 1; end if;
    end loop;

    wait until vga_done;
    errs := errs + vga_errs;
    assert errs = 0 report "TB_FAIL tb_peripherals errors=" & integer'image(errs) severity failure;
    report "TB_PASS tb_peripherals: seven_seg, PWM duty, VGA 800x525 timing and trace position";
    running <= false;
    std.env.finish;
  end process;
end architecture;
