// SPDX-License-Identifier: GPL-2.0-only
// Static PID 1 for both guests. All times below are guest monotonic-clock readings.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t now_ns(clockid_t clock_id)
{
    struct timespec ts;
    if (clock_gettime(clock_id, &ts)) abort();
    return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static void ping_pong(void)
{
    int req[2], reply[2], status;
    char token = 0;
    if (pipe(req) || pipe(reply)) abort();
    pid_t child = fork();
    if (child < 0) abort();
    if (child == 0) {
        close(req[1]);
        close(reply[0]);
        while (read(req[0], &token, 1) == 1) {
            if (write(reply[1], &token, 1) != 1) _exit(1);
        }
        _exit(0);
    }
    close(req[0]);
    close(reply[1]);
    for (int i = 0; i < 5000; ++i) {
        if (write(req[1], &token, 1) != 1 || read(reply[0], &token, 1) != 1) abort();
    }
    close(req[1]);
    close(reply[0]);
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status)) abort();
}

int main(void)
{
    struct utsname u;
    uint64_t boot = now_ns(CLOCK_BOOTTIME);
    if (uname(&u)) abort();
    uint64_t start = now_ns(CLOCK_MONOTONIC);
    for (int i = 0; i < 200000; ++i) {
        if (syscall(SYS_getpid) != 1) abort();
    }
    uint64_t syscalls = now_ns(CLOCK_MONOTONIC) - start;
    start = now_ns(CLOCK_MONOTONIC);
    ping_pong();
    uint64_t pipes = now_ns(CLOCK_MONOTONIC) - start;
    /* SeaBIOS may leave its last ANSI sequence on the current serial line. */
    printf("\nXXTX_BENCH %s %s %llu %llu %llu\n", u.release, u.machine,
           (unsigned long long)boot, (unsigned long long)syscalls, (unsigned long long)pipes);
    fflush(stdout);
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
