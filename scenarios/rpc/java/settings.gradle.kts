pluginManagement {
    includeBuild("../../../tools/java/gradle-plugins")
    repositories {
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "rpc-java-conformance"

include("armeria-grpc:scenarios")
include("armeria-grpc:opentelemetry-javaagent")
include("dubbo:scenarios")
include("dubbo:opentelemetry-javaagent")
include("dubbo:opentelemetry-library")
include("grpc:scenarios")
include("grpc:opentelemetry-javaagent")
include("grpc:opentelemetry-library")
include("sofarpc:scenarios")
include("sofarpc:opentelemetry-javaagent")
include("sofarpc:opentelemetry-library")

include("rmi:scenarios")
include("rmi:opentelemetry-javaagent")

include("thrift:scenarios")
include("thrift:opentelemetry-javaagent")
include("thrift:opentelemetry-library")

include("scenario-support", "scenario-sdk", "agent-control")
project(":scenario-support").projectDir = file("../../../tools/java/scenario-support")
project(":scenario-sdk").projectDir = file("../../../tools/java/scenario-sdk")
project(":agent-control").projectDir = file("../../../tools/java/agent-control")
