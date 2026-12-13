plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    compileOnly(libs.clickhouse.client.v2)
    implementation(project(":sql-test-client"))
}
