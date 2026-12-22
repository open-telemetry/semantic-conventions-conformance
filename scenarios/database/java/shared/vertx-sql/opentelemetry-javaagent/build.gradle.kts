plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:vertx-sql:scenarios"))
    runtimeOnly(libs.vertx.pg.client)
    add("javaAgent", libs.opentelemetry.javaagent)
}
