plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.vertx.sql.client)
    implementation(project(":sql-test-client"))
}
