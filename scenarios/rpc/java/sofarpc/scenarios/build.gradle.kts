plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.sofarpc) {
        // grpc-all pulls in unshaded grpc-netty, whose Netty modules conflict with
        // Bolt's netty-all. Exclude only grpc-all to preserve SOFARPC's separate
        // grpc-context dependency, which its filters use even for Bolt calls.
        exclude(group = "io.grpc", module = "grpc-all")
    }
    implementation(project(":scenario-support"))
}
