plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.grpc.stub)
    implementation(libs.grpc.netty.shaded)
    implementation(project(":scenario-support"))
}
