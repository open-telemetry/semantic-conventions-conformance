plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.sofarpc) {
        // Keep SOFARPC's gRPC context dependency without grpc-all's conflicting transport jars.
        exclude(group = "io.grpc", module = "grpc-all")
    }
    implementation(project(":scenario-support"))
}
