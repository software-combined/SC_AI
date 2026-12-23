# The machine for one part of the checks. Build it again when a tool or a lock file changes, and every month for
# security updates. Add each tool that your tests use: compare the skipped tests with a run on your present machines.
FROM public.ecr.aws/docker/library/python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git procps \
  && rm -rf /var/lib/apt/lists/*
COPY --from=public.ecr.aws/docker/library/node:24-slim /usr/local/bin/node /usr/local/bin/node
COPY start.sh /start.sh
# The Python image has no compiled library files, and the user below cannot save them. Without this line, every start
# of Python compiles them again. Our tests then took three times as long.
RUN python3 -m compileall -q /usr/local/lib; useradd --create-home ci && install --directory --owner=ci /work
USER ci
CMD ["sh", "/start.sh"]
