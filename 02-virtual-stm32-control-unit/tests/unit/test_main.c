/* test_main.c -- unit-test runner: prints one PASS/FAIL line per test and a total. */
#include "tinytest.h"

int tt_checks;
int tt_failures;
static int tt_tests;
static int tt_failed_tests;

void tt_run(const char *name, tt_fn fn)
{
    const int before = tt_failures;
    fn();
    tt_tests++;
    if (tt_failures != before) {
        tt_failed_tests++;
    }
    printf("%s %s\n", tt_failures == before ? "PASS" : "FAIL", name);
}

int main(void)
{
    suite_signal();
    suite_pi();
    suite_supervision();
    suite_fsm();
    suite_protocol();
    suite_plant();
    suite_app();
    printf("TOTAL tests=%d failed=%d checks=%d failed_checks=%d\n", tt_tests, tt_failed_tests, tt_checks, tt_failures);
    return tt_failures == 0 ? 0 : 1;
}
