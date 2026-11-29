FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b AS runtime
ARG COMPILER=gcc
COPY .github/actions/setup-kernel/install.sh /usr/local/share/kernel-toolchain/install.sh
RUN bash /usr/local/share/kernel-toolchain/install.sh "$COMPILER" \
    && apt-get install -y --no-install-recommends libmpc3 libmpfr6 libgmp10 libisl23 libz3-4 libxml2 libedit2 \
    && useradd --uid 1001 --create-home builder && rm -rf /var/lib/apt/lists/*

FROM runtime AS builder
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    bzip2 clang llvm lld libclang-rt-dev ninja-build cmake texinfo file gettext dejagnu libgmp-dev \
    libmpfr-dev libmpc-dev libisl-dev libxml2-dev libedit-dev libz3-dev libexpat1-dev \
    libffi-dev libncurses-dev libzstd-dev python3-dev

FROM runtime AS candidate
COPY --from=compiled / /opt/xolt/
ENV PATH="/opt/xolt/bin:${PATH}" LD_LIBRARY_PATH=/opt/xolt/lib64:/opt/xolt/lib
