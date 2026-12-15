plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(libs.vertx.redis)
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
