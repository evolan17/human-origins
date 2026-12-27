FROM python:3.12-slim AS source
RUN python -c "import urllib.request as u; u.urlretrieve('https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.2','/tmp/p.tar.gz')" && \
    echo '69f4019389af05dc1c9548deb8628e62878e6e207c03907f2b8af2016472cdaa  /tmp/p.tar.gz' | sha256sum -c - && \
    tar -xzf /tmp/p.tar.gz -C /tmp
FROM postgres:18.4-alpine AS build
RUN apk add --no-cache build-base
COPY --from=source /tmp/pgvector-0.8.2 /src
RUN make -C /src -j2 OPTFLAGS="" with_llvm=no && make -C /src install with_llvm=no DESTDIR=/installed
FROM postgres:18.4-alpine
COPY --from=build /installed/usr/local/ /usr/local/
