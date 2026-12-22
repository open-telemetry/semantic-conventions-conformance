plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":sofarpc:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
