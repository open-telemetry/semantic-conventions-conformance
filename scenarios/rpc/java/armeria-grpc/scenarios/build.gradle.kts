plugins {
    id("otel-conformance.java-conventions")
}

dependencies {
    implementation(libs.armeria.grpc)
    implementation(project(":scenario-support"))
}
