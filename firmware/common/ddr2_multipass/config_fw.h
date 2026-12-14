/* runtime.h includes this file. Each pass*.c sets PASS before including the
 * runtime, so every pass compiles against its own bundles. */
#if PASS == 1
#include "config_pass1.h"
#elif PASS == 2
#include "config_pass2.h"
#elif PASS == 3
#include "config_pass3.h"
#elif PASS == 4
#include "config_pass4.h"
#else
#error "Define PASS (1-4) before including the runtime"
#endif
