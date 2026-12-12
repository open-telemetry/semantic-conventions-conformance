plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":jetty:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
