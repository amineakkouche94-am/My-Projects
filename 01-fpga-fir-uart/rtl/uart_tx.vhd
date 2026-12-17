-- =============================================================================
-- uart_tx.vhd  --  8N1 UART transmitter
-- Design reference: report lists uart_tx.vhd, 115200 baud.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;

entity uart_tx is
  generic (CLKS_PER_BIT : positive := 868);
  port (
    clk      : in  std_logic;
    rst      : in  std_logic;
    tx_start : in  std_logic;            -- accepted when tx_busy = '0'
    tx_data  : in  std_logic_vector(7 downto 0);
    tx       : out std_logic;
    tx_busy  : out std_logic;
    tx_done  : out std_logic);           -- one-cycle pulse at end of stop bit
end entity uart_tx;

architecture rtl of uart_tx is
  type state_t is (Idle, StartBit, DataBits, StopBit);
  signal state   : state_t := Idle;
  signal clk_cnt : natural range 0 to CLKS_PER_BIT - 1 := 0;
  signal bit_idx : natural range 0 to 7 := 0;
  signal shreg   : std_logic_vector(7 downto 0) := (others => '0');
  signal tx_r    : std_logic := '1';
begin
  process (clk)
  begin
    if rising_edge(clk) then
      tx_done <= '0';
      if rst = '1' then
        state <= Idle; tx_r <= '1'; clk_cnt <= 0; bit_idx <= 0;
      else
        case state is
          when Idle =>
            tx_r <= '1';
            if tx_start = '1' then
              shreg <= tx_data; clk_cnt <= 0; state <= StartBit;
            end if;
          when StartBit =>
            tx_r <= '0';
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0; bit_idx <= 0; state <= DataBits;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
          when DataBits =>
            tx_r <= shreg(bit_idx);
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0;
              if bit_idx = 7 then state <= StopBit; else bit_idx <= bit_idx + 1; end if;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
          when StopBit =>
            tx_r <= '1';
            if clk_cnt = CLKS_PER_BIT - 1 then
              clk_cnt <= 0; tx_done <= '1'; state <= Idle;
            else
              clk_cnt <= clk_cnt + 1;
            end if;
        end case;
      end if;
    end if;
  end process;
  tx      <= tx_r;
  tx_busy <= '0' when state = Idle else '1';
end architecture rtl;
