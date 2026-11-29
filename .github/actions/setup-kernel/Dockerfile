FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
ARG COMPILER
COPY install.sh /usr/local/share/kernel-toolchain/install.sh
RUN bash /usr/local/share/kernel-toolchain/install.sh "$COMPILER" \
    && useradd --uid 1001 --create-home builder \
    && rm -rf /var/lib/apt/lists/*
