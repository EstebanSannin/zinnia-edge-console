# Build context: repository root.
#
# Torizon's TensorFlow Lite image for i.MX 8 brings the NXP NPU userspace
# (OpenVX driver, TIM-VX and the TFLite VX delegate) matching the kernel driver
# in Torizon OS. Using it means accepting the NXP EULA (ACCEPT_FSL_EULA=1).
FROM torizon/tensorflow-lite-imx8:4

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends python3 python3-venv && \
    rm -rf /var/lib/apt/lists/* && \
    python3 -m venv /venv
ENV PATH=/venv/bin:$PATH

# SSD MobileNet V1, quantized, trained on COCO (Apache-2.0, TensorFlow model garden).
ADD https://storage.googleapis.com/download.tensorflow.org/models/tflite/coco_ssd_mobilenet_v1_1.0_quant_2018_06_29.zip /tmp/model.zip
RUN python3 -m zipfile -e /tmp/model.zip /opt/models && rm /tmp/model.zip

WORKDIR /app
COPY vision/pyproject.toml ./
COPY vision/vision_service ./vision_service
RUN pip install .

ENV MODEL=/opt/models/detect.tflite \
    DELEGATE=/usr/lib/libvx_delegate.so
USER torizon
EXPOSE 8081
CMD ["vision-service"]
