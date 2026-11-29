#include <linux/bpf.h>

/* The diagnostic program always passes the packet on the private dummy link. */
__attribute__((section("xdp"), used))
int pass_packet(struct xdp_md *context)
{
    (void)context;
    return XDP_PASS;
}

__attribute__((section("license"), used))
char lab_program_license[] = "GPL";
