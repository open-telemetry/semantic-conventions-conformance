plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":scenario-support"))
    implementation(project(":sql-test-client"))
    implementation(libs.clickhouse.client.v2)
    add("javaAgent", libs.opentelemetry.javaagent)
}
