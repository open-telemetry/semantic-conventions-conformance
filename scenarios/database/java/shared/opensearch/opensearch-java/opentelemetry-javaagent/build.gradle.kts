plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":scenario-support"))
    implementation(libs.opensearch.java)
    implementation(libs.jackson.databind)
    implementation(libs.reactivestreams)
    add("javaAgent", libs.opentelemetry.javaagent)
}
