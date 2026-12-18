plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:clickhouse:client-v2:scenarios"))
    implementation(project(":scenario-sdk"))
}
