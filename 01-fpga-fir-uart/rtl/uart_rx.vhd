-- =============================================================================
-- uart_rx.vhd  --  8N1 UART receiver, mid-bit sampling
-- Design reference: report lists uart_rx.vhd, 115200 baud.
-- CLKS_PER_BIT = CLK_FREQ / BAUD (868 for 100 MHz / 115200, error +0.006 %).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity uart_rx is
  generic (CLKS_PER_BIT : positive := 868);
  port (
    clk       : in  std_logic;
    rst       : in  std_logic;
    rx        : in  std_logic;
    rx_data   : out std_logic_vector(7 downto 0);
    rx_valid  : out std_logic;           -- one-cycle pulse per good frame
    frame_err : out std_logic);          -- one-cycle pulse if stop bit is '0'
end entity uart_rx;

architecture rtl of uart_rx is
  type state_t is (Idle, StartBit, DataBits, StopBit);
  signal state    : state_t := Idle;
  signal rx_meta, rx_sync : std_logic := '1';   -- two-flop synchroniser
  signal clk_cnt  : natural range 0 to CLKS_PER_BIT - 1 := 0;
  signal bit_idx  : natural range 0 to 7 := 0;
  signal shreg    : std_logic_vector(7 downto 0) := (others => '0');
begin
  process (clk)
  begin
    if rising_edge(clk) then
      rx_meta   <= rx;
      rx_sync   <= rx_meta;
      rx_valid  <= '0';
      frame_err <= '0';
      if rst = '1' then
        state <= Idle; clk_cnt <= 0; bit_idx <= 0;
      else
        case state is
          when Idle =>
            clk_cnt <= 0; bit_idx <= 0;
            if rx_sync = '0' then
              state <= StartBit;
            end if;
          when StartBit =>                       -- wait half a bit, confirm start
            if clk_cnt = (CLKS_PER_BIT - 1) / 2 then
              clk_cnt <= 0;
              if rx_sync = '0' then state <= DataBits; else state <= Idle; end if;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
          when DataBits =>                       -- sample in the middle of each bit
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              shreg <= rx_sync & shreg(7 downto 1);   -- LSB first
              if bit_idx = 7 then state <= StopBit; else bit_idx <= bit_idx + 1; end if;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
          when StopBit =>
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              if rx_sync = '1' then rx_valid <= '1'; else frame_err <= '1'; end if;
              state <= Idle;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
        end case;
      end if;
    end if;
  end process;
  rx_data <= shreg;
end architecture rtl;
