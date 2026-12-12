plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":google-http-client:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
