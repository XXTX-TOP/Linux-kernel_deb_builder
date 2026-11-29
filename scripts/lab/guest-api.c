/* Ordinary API behaviour probes, run only by the isolated guest init script. */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <unistd.h>

static int affinity(void)
{
    cpu_set_t desired, actual;
    CPU_ZERO(&desired);
    CPU_SET(0, &desired);
    if (sched_setaffinity(0, sizeof(desired), &desired) || sched_getaffinity(0, sizeof(actual), &actual))
        return 1;
    return !(CPU_COUNT(&actual) == 1 && CPU_ISSET(0, &actual));
}

static int seccomp_mode(void)
{
    struct sock_filter instructions[] = { BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW) };
    struct sock_fprog program = { .len = 1, .filter = instructions };
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
        return 1;
    if (prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program))
        return (errno == EINVAL || errno == ENOSYS) ? 4 : 1;
    return prctl(PR_GET_SECCOMP) != SECCOMP_MODE_FILTER;
}

int main(int argc, char **argv)
{
    if (argc != 2)
        return 2;
    if (!strcmp(argv[1], "affinity"))
        return affinity();
    if (!strcmp(argv[1], "seccomp"))
        return seccomp_mode();
    if (!strcmp(argv[1], "bbr")) {
        char name[32] = {0};
        socklen_t length = sizeof(name);
        int fd = socket(AF_INET, SOCK_STREAM, 0);
        if (fd < 0 || setsockopt(fd, IPPROTO_TCP, TCP_CONGESTION, "bbr", 3) ||
            getsockopt(fd, IPPROTO_TCP, TCP_CONGESTION, name, &length))
            return 1;
        close(fd);
        return strcmp(name, "bbr") != 0;
    }
    if (!strcmp(argv[1], "mapping")) {
        void *region = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (region == MAP_FAILED)
            return 1;
        printf("%p\n", region);
        return munmap(region, 4096) != 0;
    }
    return 2;
}
