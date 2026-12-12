plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":ktor:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
