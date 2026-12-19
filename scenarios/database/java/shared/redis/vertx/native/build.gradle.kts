plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:redis:vertx:scenarios"))
    implementation(project(":scenario-sdk"))
    implementation(libs.vertx.opentelemetry)
}
