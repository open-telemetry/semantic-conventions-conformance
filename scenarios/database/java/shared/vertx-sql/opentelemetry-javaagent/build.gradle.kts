plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:vertx-sql:scenarios"))
    implementation(project(":scenario-support"))
    runtimeOnly(libs.vertx.pg.client)
    add("javaAgent", libs.opentelemetry.javaagent)
}
