plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:redis:vertx:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
