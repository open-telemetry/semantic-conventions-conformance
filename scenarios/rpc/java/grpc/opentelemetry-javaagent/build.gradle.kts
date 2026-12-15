plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":grpc:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
