pluginManagement {
    includeBuild("../../../tools/java/gradle-plugins")
    repositories {
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "database-java-conformance"

include("shared:cassandra:java-driver:opentelemetry-javaagent")
include("shared:cassandra:java-driver:opentelemetry-library")
include("shared:cassandra:java-driver:scenarios")
include("shared:clickhouse:client-v2:scenarios")
include("shared:clickhouse:client-v2:opentelemetry-javaagent")
include("shared:clickhouse:client-v2:native")
include("shared:couchbase:java-client:opentelemetry-javaagent")
include("shared:couchbase:java-client:native")
include("shared:couchbase:java-client:scenarios")
include("shared:elasticsearch:elasticsearch-java:native-instrumentation")
include("shared:hbase:hbase-client:native")
include("shared:hbase:hbase-client:scenarios")
include("shared:jdbc:mysql-native")
include("shared:jdbc:opentelemetry-javaagent")
include("shared:jdbc:opentelemetry-library")
include("shared:jdbc:oracle-observability")
include("shared:jdbc:scenarios")
include("shared:mongodb:reactive:opentelemetry-javaagent")
include("shared:mongodb:reactive:opentelemetry-library")
include("shared:mongodb:reactive:scenarios")
include("shared:mongodb:support")
include("shared:mongodb:sync:opentelemetry-javaagent")
include("shared:mongodb:sync:opentelemetry-library")
include("shared:mongodb:sync:scenarios")
include("shared:opensearch:opensearch-java:opentelemetry-javaagent")
include("shared:postgresql:r2dbc:opentelemetry-javaagent")
include("shared:postgresql:r2dbc:opentelemetry-library")
include("shared:postgresql:r2dbc:scenarios")
include("shared:redis:jedis:opentelemetry-javaagent")
include("shared:redis:lettuce:opentelemetry-javaagent")
include("shared:redis:lettuce:opentelemetry-library")
include("shared:redis:lettuce:scenarios")
include("shared:redis:rediscala:opentelemetry-javaagent")
include("shared:redis:redisson:opentelemetry-javaagent")
include("shared:redis:vertx:native")
include("shared:redis:vertx:opentelemetry-javaagent")
include("shared:redis:vertx:scenarios")
include("shared:vertx-sql:native")
include("shared:vertx-sql:opentelemetry-javaagent")
include("shared:vertx-sql:scenarios")

fun shared(name: String, directory: String) {
    include(name)
    project(":$name").projectDir = file(directory)
}

shared("scenario-support", "../../../tools/java/scenario-support")
shared("scenario-sdk", "../../../tools/java/scenario-sdk")
shared("agent-control", "../../../tools/java/agent-control")
shared("sql-test-client", "../../../tools/database/sql-test-client/java")
