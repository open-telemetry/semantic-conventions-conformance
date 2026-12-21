plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:vertx-sql:scenarios"))
    implementation(project(":scenario-sdk"))
    implementation(libs.vertx.opentelemetry)
    runtimeOnly(libs.vertx.pg.client)
}
