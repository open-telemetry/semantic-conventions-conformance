plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:clickhouse:client-v2:scenarios"))
    implementation(project(":scenario-support"))
    implementation(libs.clickhouse.client.v2)
    add("javaAgent", libs.opentelemetry.javaagent)
}
