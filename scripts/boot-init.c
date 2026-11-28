#include <stdio.h>
#include <sys/reboot.h>
#include <sys/utsname.h>
#include <unistd.h>
int main(void) {
    struct utsname u;
    if (uname(&u) == 0) {
        printf("XXTX_BOOT_OK %s %s\n", u.release, u.machine);
        fflush(stdout);
    }
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
