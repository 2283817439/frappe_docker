# Override with a CI-verified immutable tag/digest in production.
ARG FLUTTER_IMAGE=ghcr.io/cirruslabs/flutter:stable
FROM ${FLUTTER_IMAGE} AS flutter-build

WORKDIR /workspace
# The kit keeps platform boilerplate out of source control; create Android files
# first, then overlay pubspec.yaml and lib/ from the build context.
RUN flutter create --platforms=android --project-name frappe_pda_client --org com.example .
COPY . .
RUN flutter pub get \
    && flutter build apk --release

# The final image is only an artifact exporter; it is not a running PDA service.
FROM alpine:3.21 AS apk-export
COPY --from=flutter-build \
  /workspace/build/app/outputs/flutter-apk/app-release.apk \
  /artifact/app-release.apk
RUN mkdir -p /artifacts
VOLUME ["/artifacts"]
CMD ["sh", "-c", "cp /artifact/app-release.apk /artifacts/pda-client.apk && echo 'APK exported to /artifacts/pda-client.apk'"]
