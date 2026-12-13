plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:opensearch:opensearch-java:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
