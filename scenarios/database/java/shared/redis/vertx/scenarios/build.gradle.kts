plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.vertx.redis)
    implementation(project(":scenario-support"))
}
