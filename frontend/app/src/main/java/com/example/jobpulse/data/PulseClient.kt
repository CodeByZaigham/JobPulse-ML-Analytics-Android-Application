package com.example.jobpulse.data

import java.io.IOException
import java.io.InterruptedIOException
import java.net.UnknownServiceException
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Response
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

// Allow additive fields. Missing keys, null required values and non-finite numbers fail.
private val json = Json { ignoreUnknownKeys = true }
private val transport = OkHttpClient.Builder()
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(12, TimeUnit.SECONDS)
    .callTimeout(20, TimeUnit.SECONDS)
    .retryOnConnectionFailure(false)
    .followRedirects(false)
    .build()

private class MissingDataException : IOException()
class SnapshotChangedException : IOException()

/** Pin the export on the first successful data request, even if requests race. */
private class SnapshotGuard : Interceptor {
    private val current = AtomicReference<String?>(null)

    fun verify(id: String?) {
        if (id.isNullOrBlank()) throw MissingDataException()
        current.compareAndSet(null, id)
        if (current.get() != id) throw SnapshotChangedException()
    }

    override fun intercept(chain: Interceptor.Chain): Response {
        val response = chain.proceed(chain.request())
        if (!response.isSuccessful) return response
        try {
            if (response.code == 204 || response.code == 205 || response.body?.contentLength() == 0L) {
                throw MissingDataException()
            }
            if (response.request.url.encodedPath != "/health") {
                verify(response.header("X-JobPulse-Snapshot"))
            }
            return response
        } catch (error: IOException) {
            response.close()
            throw error
        }
    }
}

/** Use one instance across screens. Start a new session when refreshing the full catalog. */
fun createApi(baseUrl: String): PulseApi {
    val root = baseUrl.trim().trimEnd('/').removeSuffix("/api/v1") + "/"
    val guard = SnapshotGuard()
    val api = Retrofit.Builder()
        .baseUrl(root)
        .client(transport.newBuilder().addInterceptor(guard).build())
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(PulseApi::class.java)

    return object : PulseApi by api {
        override suspend fun metadata(): Metadata =
            api.metadata().also { guard.verify(it.snapshotId) }
    }
}

private fun httpError(error: HttpException): String {
    val detail = try {
        error.response()?.errorBody()?.use { json.decodeFromString<ErrorResponse>(it.string()).error }
    } catch (_: SerializationException) {
        null
    } catch (_: IOException) {
        null
    }
    return when (error.code()) {
        503 -> "FastAPI is running, but the dataset is not ready. Check the server log."
        404 -> if (detail?.code == "unknown_market") "This market is unavailable. Refresh the list."
               else "This endpoint is unavailable. Check the JobPulse server address."
        422 -> detail?.message?.takeIf { it.isNotBlank() } ?: "Check the selected filters and dates."
        in 500..599 -> "The server could not load this data (HTTP ${error.code()}). Try again."
        else -> "The request failed (HTTP ${error.code()})."
    }
}

fun apiError(e: Exception): String = when (e) {
    is CancellationException -> throw e
    is HttpException -> httpError(e)
    is SnapshotChangedException -> "The dataset changed. Refresh JobPulse to load the new data."
    is MissingDataException, is SerializationException -> "The server returned incomplete or invalid data."
    is InterruptedIOException -> "The server took too long to respond. Try again."
    is UnknownServiceException -> "This connection is blocked. Check the server address and app configuration."
    is IOException -> "Cannot reach JobPulse. Check that FastAPI is running and the connection is correct."
    else -> "Could not load this data. Try again."
}
