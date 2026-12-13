plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:couchbase:java-client:scenarios"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
