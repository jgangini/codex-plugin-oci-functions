FROM container-registry.oracle.com/oci_functions/python:3.12-dev AS build
WORKDIR /function
# plugin-oci-functions: locked runtime export
COPY requirements.txt .
RUN pip3 install --disable-pip-version-check --no-cache-dir --require-hashes --target /python -r requirements.txt

FROM container-registry.oracle.com/oci_functions/python:3.12
WORKDIR /function
COPY --from=build /python /python
COPY app/ ./app/
COPY func.py .
ENV PYTHONPATH=/function:/python
ENTRYPOINT ["/python/bin/fdk", "/function/func.py", "handler"]
