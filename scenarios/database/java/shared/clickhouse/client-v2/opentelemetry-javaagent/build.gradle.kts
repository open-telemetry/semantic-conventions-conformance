plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:clickhouse:client-v2:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
