plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.clickhouse.client.v2)
    implementation(project(":scenario-support"))
    implementation(project(":sql-test-client"))
}
