/* tinytest.h -- minimal unit-test macros (no external framework). Each CHECK counts one assertion;
 * a failed CHECK prints file:line and the expression, and makes the runner exit with status 1. */
#ifndef TINYTEST_H
#define TINYTEST_H

#include <stdio.h>
#include <string.h>

extern int tt_checks;
extern int tt_failures;

#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        tt_checks++;                                                                                                   \
        if (!(cond)) {                                                                                                 \
            tt_failures++;                                                                                             \
            printf("%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond);                                            \
        }                                                                                                              \
    } while (0)

#define CHECK_NEAR(a, b, tol)                                                                                          \
    do {                                                                                                               \
        const double tt_a = (double)(a), tt_b = (double)(b);                                                           \
        tt_checks++;                                                                                                   \
        if (!(tt_a - tt_b <= (tol) && tt_b - tt_a <= (tol))) {                                                         \
            tt_failures++;                                                                                             \
            printf("%s:%d: CHECK_NEAR failed: %s = %.9g, %s = %.9g, tol %g\n", __FILE__, __LINE__, #a, tt_a, #b, tt_b, \
                   (double)(tol));                                                                                     \
        }                                                                                                              \
    } while (0)

#define CHECK_STR(a, b)                                                                                                \
    do {                                                                                                               \
        tt_checks++;                                                                                                   \
        if (strcmp((a), (b)) != 0) {                                                                                   \
            tt_failures++;                                                                                             \
            printf("%s:%d: CHECK_STR failed: \"%s\" != \"%s\"\n", __FILE__, __LINE__, (a), (b));                       \
        }                                                                                                              \
    } while (0)

typedef void (*tt_fn)(void);
void tt_run(const char *name, tt_fn fn);

/* suites */
void suite_signal(void);
void suite_pi(void);
void suite_supervision(void);
void suite_fsm(void);
void suite_protocol(void);
void suite_plant(void);
void suite_app(void);

#endif /* TINYTEST_H */
