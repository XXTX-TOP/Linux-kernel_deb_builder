FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
ARG EXPERIMENT
ARG LLVM_VERSION
COPY .github/actions/setup-kernel/install.sh /tmp/install.sh
COPY scripts/xolt/kernel-llvm.sh scripts/xolt/llvm-lock.json /usr/local/share/xolt/
RUN bash /tmp/install.sh clang && \
    case "$(dpkg --print-architecture)" in amd64) qemu=qemu-system-x86 ;; arm64) qemu=qemu-system-arm ;; esac && \
    case "$EXPERIMENT" in \
        gcc) extra='gcc-13 gcc-14' ;; \
        clang) extra='clang-18 llvm-18 lld-18 clang-19 llvm-19 lld-19' ;; \
        upstream|linker|assembler) extra='clang-18 llvm-18 lld-18' ;; \
        *) exit 2 ;; \
    esac && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$qemu" $extra && \
    if [ "$EXPERIMENT" = upstream ]; then bash /usr/local/share/xolt/kernel-llvm.sh "$LLVM_VERSION" /opt/kernel-llvm; fi && \
    useradd --uid 1001 --create-home builder && rm -rf /var/lib/apt/lists/*
ENV PATH="/opt/kernel-llvm/bin:${PATH}"
