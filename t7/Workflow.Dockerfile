ARG CANDIDATE=scratch
FROM ${CANDIDATE}
USER node
RUN --network=none --mount=type=tmpfs,target=/tmp --mount=type=bind,source=t6/WF-01.json,target=/tmp/WF-01.json --mount=type=bind,source=t7/WF-02.json,target=/tmp/WF-02.json --mount=type=bind,source=t6/candidate.cjs,target=/tmp/candidate.cjs ["node","/tmp/candidate.cjs"]
