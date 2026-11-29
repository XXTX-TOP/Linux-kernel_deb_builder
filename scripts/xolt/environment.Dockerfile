FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e AS old
RUN apt-get update && apt-get install -y --no-install-recommends make dwarves binutils pax-utils python3-pyelftools
COPY environment-tools.sh /stage-tools
RUN bash /stage-tools /opt/bookworm make pahole as ld.bfd ar nm strip objcopy objdump readelf

FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update && apt-get install -y --no-install-recommends build-essential gcc-13 gcc-14 \
    flex bison bc libssl-dev libelf-dev pkg-config cpio kmod file ccache sccache dwarves llvm \
    autoconf automake autopoint gettext libtool linux-perf strace rsync jq python3 git curl ca-certificates xz-utils libzstd-dev zlib1g-dev libgdbm-dev \
    && sed 's/^Types: deb$/Types: deb-src/' /etc/apt/sources.list.d/debian.sources >/etc/apt/sources.list.d/source.sources \
    && apt-get update && cd /tmp && apt-get source make-dfsg && mv make-dfsg-*/ /opt/make-source \
    && cd /opt/make-source && autoreconf -fi
COPY --from=old /opt/bookworm /opt/bookworm
COPY environment-tools.sh /stage-tools
RUN bash /stage-tools --make /opt/make-source && install -d -m1777 /work
