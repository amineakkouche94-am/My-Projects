/* test_protocol.c -- line buffer, command parser, checksum, number and frame formatting. */
#include <math.h>

#include "tcu_protocol.h"
#include "tinytest.h"

static tcu_parse_status_t parse(const char *line, tcu_command_t *cmd)
{
    return tcu_parse_command(line, strlen(line), cmd);
}

static void test_parse_simple_commands(void)
{
    tcu_command_t c;
    CHECK(parse("START", &c) == TCU_PARSE_OK && c.type == TCU_CMD_START);
    CHECK(parse("start", &c) == TCU_PARSE_OK && c.type == TCU_CMD_START);
    CHECK(parse("  Start  ", &c) == TCU_PARSE_OK && c.type == TCU_CMD_START);
    CHECK(parse("STOP", &c) == TCU_PARSE_OK && c.type == TCU_CMD_STOP);
    CHECK(parse("RESET", &c) == TCU_PARSE_OK && c.type == TCU_CMD_RESET);
    CHECK(parse("status", &c) == TCU_PARSE_OK && c.type == TCU_CMD_STATUS);
}

static void test_parse_setpoint_values(void)
{
    tcu_command_t c;
    CHECK(parse("SP 45", &c) == TCU_PARSE_OK && c.type == TCU_CMD_SETPOINT);
    CHECK_NEAR(c.value, 45.0, 0.0);
    CHECK(parse("sp 47.5", &c) == TCU_PARSE_OK);
    CHECK_NEAR(c.value, 47.5, 0.0);
    CHECK(parse("SP   52.25", &c) == TCU_PARSE_OK);
    CHECK_NEAR(c.value, 52.25, 0.0);
    CHECK(parse("SP -5.05", &c) == TCU_PARSE_OK);
    CHECK_NEAR(c.value, -5.05, 1e-6);
    CHECK(parse("SP +1.5", &c) == TCU_PARSE_OK);
    CHECK_NEAR(c.value, 1.5, 0.0);
    CHECK(parse("SP 999.99", &c) == TCU_PARSE_OK); /* syntax only: range is checked by tcu_step */
    CHECK_NEAR(c.value, 999.99, 1e-4);
    CHECK(parse("SP 0", &c) == TCU_PARSE_OK);
    CHECK_NEAR(c.value, 0.0, 0.0);
}

static void test_parse_errors(void)
{
    tcu_command_t c;
    CHECK(parse("", &c) == TCU_PARSE_EMPTY);
    CHECK(parse("    ", &c) == TCU_PARSE_EMPTY);
    CHECK(parse("FOO", &c) == TCU_PARSE_UNKNOWN);
    CHECK(parse("STARTX", &c) == TCU_PARSE_UNKNOWN);
    CHECK(parse("STAR", &c) == TCU_PARSE_UNKNOWN);
    CHECK(parse("START 1", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP 4x", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP 1234", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP 1.234", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP 1.", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP .5", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP 45 46", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP --5", &c) == TCU_PARSE_SYNTAX);
    CHECK(parse("SP -", &c) == TCU_PARSE_SYNTAX);
    CHECK(c.type == TCU_CMD_NONE); /* output cleared on error */
}

static void test_linebuf_assembles_lines(void)
{
    tcu_linebuf_t lb;
    tcu_linebuf_init(&lb);
    const char *line = NULL;
    size_t len = 0u;
    const char *in = "SP 45\r\n";
    tcu_line_status_t st = TCU_LINE_NONE;
    for (const char *p = in; *p != '\0'; p++) {
        st = tcu_linebuf_push(&lb, *p, &line, &len);
        if (*p != '\n') {
            CHECK(st == TCU_LINE_NONE);
        }
    }
    CHECK(st == TCU_LINE_READY);
    CHECK(len == 5u);
    CHECK_STR(line, "SP 45");
}

static void test_linebuf_length_limit(void)
{
    tcu_linebuf_t lb;
    tcu_linebuf_init(&lb);
    const char *line = NULL;
    size_t len = 0u;
    tcu_line_status_t st = TCU_LINE_NONE;
    for (unsigned i = 0u; i < TCU_LINE_MAX - 1u; i++) { /* 31 characters: accepted */
        st = tcu_linebuf_push(&lb, 'A', &line, &len);
    }
    st = tcu_linebuf_push(&lb, '\n', &line, &len);
    CHECK(st == TCU_LINE_READY && len == TCU_LINE_MAX - 1u);
    for (unsigned i = 0u; i < TCU_LINE_MAX; i++) { /* 32 characters: discarded */
        st = tcu_linebuf_push(&lb, 'B', &line, &len);
    }
    st = tcu_linebuf_push(&lb, '\n', &line, &len);
    CHECK(st == TCU_LINE_OVERFLOW);
    const char *next = "STOP\n";
    for (const char *p = next; *p != '\0'; p++) {
        st = tcu_linebuf_push(&lb, *p, &line, &len);
    }
    CHECK(st == TCU_LINE_READY);
    CHECK_STR(line, "STOP"); /* recovered after the over-long line */
}

static void test_checksum_and_frame(void)
{
    CHECK(tcu_checksum("TCU", 3u) == (0x54u ^ 0x43u ^ 0x55u));
    CHECK(tcu_checksum("", 0u) == 0u);
    char buf[16];
    CHECK(tcu_frame(buf, sizeof buf, "TCU", 3u) == 9u);
    CHECK_STR(buf, "$TCU*42\r\n");
    CHECK(tcu_frame(buf, 9u, "TCU", 3u) == 0u); /* no room for the terminator */
    CHECK(tcu_frame(buf, 10u, "TCU", 3u) == 9u);
}

static void test_format_u32(void)
{
    char b[12];
    CHECK(tcu_format_u32(b, sizeof b, 0u) == 1u);
    CHECK_STR(b, "0");
    CHECK(tcu_format_u32(b, sizeof b, 4294967295u) == 10u);
    CHECK_STR(b, "4294967295");
    CHECK(tcu_format_u32(b, 3u, 1234u) == 0u);
}

static void test_format_fixed(void)
{
    char b[24];
    CHECK(tcu_format_fixed(b, sizeof b, 45.0f, 2u) == 5u);
    CHECK_STR(b, "45.00");
    (void)tcu_format_fixed(b, sizeof b, 0.125f, 2u); /* exactly half: away from zero */
    CHECK_STR(b, "0.13");
    (void)tcu_format_fixed(b, sizeof b, -0.125f, 2u);
    CHECK_STR(b, "-0.13");
    (void)tcu_format_fixed(b, sizeof b, 2.5f, 0u);
    CHECK_STR(b, "3");
    (void)tcu_format_fixed(b, sizeof b, -2.5f, 0u);
    CHECK_STR(b, "-3");
    (void)tcu_format_fixed(b, sizeof b, -0.004f, 2u); /* rounds to zero: no "-0.00" */
    CHECK_STR(b, "0.00");
    (void)tcu_format_fixed(b, sizeof b, 66.6f, 1u);
    CHECK_STR(b, "66.6");
    (void)tcu_format_fixed(b, sizeof b, -40.0625f, 3u);
    CHECK_STR(b, "-40.063");
    (void)tcu_format_fixed(b, sizeof b, 1.05f, 2u); /* 1.0499999523 in binary */
    CHECK_STR(b, "1.05");
    (void)tcu_format_fixed(b, sizeof b, NAN, 2u);
    CHECK_STR(b, "NaN");
    (void)tcu_format_fixed(b, sizeof b, 1e12f, 2u); /* clamped to 1e9 (999999999 rounds to 1e9 in float) */
    CHECK_STR(b, "10000000.00");
    CHECK(tcu_format_fixed(b, sizeof b, 1.0f, 4u) == 0u);
    CHECK(tcu_format_fixed(b, 5u, 45.0f, 2u) == 0u);
    CHECK(tcu_format_fixed(b, 6u, 45.0f, 2u) == 5u);
    CHECK(tcu_format_fixed(b, 3u, NAN, 2u) == 0u);
}

static void test_format_telemetry(void)
{
    tcu_outputs_t o;
    memset(&o, 0, sizeof o);
    o.state = TCU_STATE_RUN;
    o.temp_raw_c = 44.93f;
    o.temp_filt_c = 44.926f;
    o.setpoint_c = 45.0f;
    o.duty = 0.268f;
    o.faults_latched = 0x21u;
    o.faults_active = 0x01u;
    char b[TCU_FRAME_MAX];
    const size_t n = tcu_format_telemetry(b, sizeof b, 240000u, &o);
    const char *payload = "TCU,240000,RUN,44.93,44.93,45.00,26.8,21,01";
    char expect[TCU_FRAME_MAX];
    (void)tcu_frame(expect, sizeof expect, payload, strlen(payload));
    CHECK_STR(b, expect);
    CHECK(n == strlen(expect));
    CHECK(tcu_format_telemetry(b, 20u, 0u, &o) == 0u);
}

static void test_format_event(void)
{
    char b[TCU_FRAME_MAX];
    char expect[TCU_FRAME_MAX];
    (void)tcu_format_event(b, sizeof b, 500u, "STATE", "INIT", "IDLE");
    (void)tcu_frame(expect, sizeof expect, "EVT,500,STATE,INIT,IDLE", 23u);
    CHECK_STR(b, expect);
    (void)tcu_format_event(b, sizeof b, 0u, "X", "Y", NULL);
    (void)tcu_frame(expect, sizeof expect, "EVT,0,X,Y", 9u);
    CHECK_STR(b, expect);
    char longarg[120];
    memset(longarg, 'A', sizeof longarg - 1u);
    longarg[sizeof longarg - 1u] = '\0';
    CHECK(tcu_format_event(b, sizeof b, 0u, "X", longarg, NULL) == 0u); /* does not fit: dropped */
}

static void test_names(void)
{
    CHECK_STR(tcu_command_name(TCU_CMD_START), "START");
    CHECK_STR(tcu_command_name(TCU_CMD_STOP), "STOP");
    CHECK_STR(tcu_command_name(TCU_CMD_RESET), "RESET");
    CHECK_STR(tcu_command_name(TCU_CMD_SETPOINT), "SP");
    CHECK_STR(tcu_command_name(TCU_CMD_STATUS), "STATUS");
    CHECK_STR(tcu_command_name(TCU_CMD_NONE), "NONE");
    CHECK_STR(tcu_cmd_result_name(TCU_CMD_RESULT_OK), "OK");
    CHECK_STR(tcu_cmd_result_name(TCU_CMD_RESULT_REJ_STATE), "REJ_STATE");
    CHECK_STR(tcu_cmd_result_name(TCU_CMD_RESULT_REJ_RANGE), "REJ_RANGE");
    CHECK_STR(tcu_cmd_result_name(TCU_CMD_RESULT_REJ_ACTIVE), "REJ_ACTIVE");
    CHECK_STR(tcu_cmd_result_name(TCU_CMD_RESULT_NONE), "NONE");
}

void suite_protocol(void)
{
    tt_run("protocol.parse_simple_commands", test_parse_simple_commands);
    tt_run("protocol.parse_setpoint_values", test_parse_setpoint_values);
    tt_run("protocol.parse_errors", test_parse_errors);
    tt_run("protocol.linebuf_assembles_lines", test_linebuf_assembles_lines);
    tt_run("protocol.linebuf_length_limit", test_linebuf_length_limit);
    tt_run("protocol.checksum_and_frame", test_checksum_and_frame);
    tt_run("protocol.format_u32", test_format_u32);
    tt_run("protocol.format_fixed", test_format_fixed);
    tt_run("protocol.format_telemetry", test_format_telemetry);
    tt_run("protocol.format_event", test_format_event);
    tt_run("protocol.names", test_names);
}
