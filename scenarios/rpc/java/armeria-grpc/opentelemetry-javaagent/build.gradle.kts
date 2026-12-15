plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":armeria-grpc:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
