ARG CANDIDATE=scratch
FROM ${CANDIDATE}
USER node
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=type=bind,source=WF-01.json,target=/tmp/WF-01.json --mount=type=bind,source=candidate.cjs,target=/tmp/candidate.cjs ["node","/tmp/candidate.cjs"]
