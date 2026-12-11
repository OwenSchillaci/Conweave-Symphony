FROM ubuntu:20.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       build-essential ca-certificates python-is-python2 python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir numpy==1.24.4 matplotlib==3.7.5

WORKDIR /simulator
COPY . .
ARG ENABLE_TESTS=0
RUN if [ "$ENABLE_TESTS" = 1 ]; then \
        CXXFLAGS_EXTRA="-fpermissive" ./waf configure --build-profile=optimized --disable-python --enable-tests; \
    else \
        ./waf configure --build-profile=optimized --disable-python; \
    fi && ./waf build \
    && chmod a+r build/ns3/*.h

ARG SOURCE_REVISION=unknown
ARG SOURCE_TREE_STATE=unknown
ENV SIMULATOR_SOURCE_REVISION=${SOURCE_REVISION} SIMULATOR_SOURCE_TREE_STATE=${SOURCE_TREE_STATE}
ENV MPLBACKEND=Agg MPLCONFIGDIR=/tmp/matplotlib
CMD ["bash"]
