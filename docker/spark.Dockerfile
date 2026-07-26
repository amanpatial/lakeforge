# =============================================================================
# Custom Spark image with S3A support (to read/write MinIO).
# =============================================================================
# The stock Spark image cannot talk to S3/MinIO out of the box - it lacks the
# Hadoop AWS connector and the AWS SDK. We bake in matching versions:
#   * hadoop-aws MUST match the Hadoop version Spark 3.5.x is built against (3.3.4)
#   * aws-java-sdk-bundle MUST match that hadoop-aws release (1.12.262)
# Mismatched versions are the #1 cause of cryptic S3A ClassNotFound errors.
# =============================================================================
FROM apache/spark:3.5.3

USER root

# ADD can fetch remote URLs at build time; --chmod makes the jars world-readable.
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
    /opt/spark/jars/
ADD --chmod=644 \
    https://repo1.maven.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar \
    /opt/spark/jars/

# ---- Phase 5: Apache Iceberg (table format) ----
# iceberg-spark-runtime MUST match Spark's major.minor + Scala version
# (3.5 / Scala 2.12). The Postgres JDBC driver backs the Iceberg JDBC catalog.
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/iceberg/iceberg-spark-runtime-3.5_2.12/1.6.1/iceberg-spark-runtime-3.5_2.12-1.6.1.jar \
    /opt/spark/jars/
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.4/postgresql-42.7.4.jar \
    /opt/spark/jars/

# ---- Phase 7: Kafka source for Structured Streaming ----
# spark-sql-kafka-0-10 is the connector; it needs kafka-clients (the version
# Spark 3.5 ships), commons-pool2 (connection pooling), and the token provider.
# All four MUST be present or you get ClassNotFound at stream start.
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.3/spark-sql-kafka-0-10_2.12-3.5.3.jar \
    /opt/spark/jars/
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.3/spark-token-provider-kafka-0-10_2.12-3.5.3.jar \
    /opt/spark/jars/
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar \
    /opt/spark/jars/
ADD --chmod=644 \
    https://repo1.maven.org/maven2/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar \
    /opt/spark/jars/

USER spark
