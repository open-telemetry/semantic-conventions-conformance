plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":thrift:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
