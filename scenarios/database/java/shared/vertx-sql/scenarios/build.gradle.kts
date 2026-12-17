plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.vertx.sql.client)
    implementation(project(":scenario-support"))
    implementation(project(":sql-test-client"))
}
