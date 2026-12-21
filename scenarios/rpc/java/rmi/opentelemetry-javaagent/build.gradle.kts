plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":rmi:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
