package com.example.jobpulse.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.example.jobpulse.*
import com.example.jobpulse.data.Status

@Composable
fun SystemPage(vm: PulseViewModel) {
    Heading("Connection","JobPulse · FastAPI")
    Panel {
        Title("Local server")
        Choices(Host.entries.map { it.title },vm.host.ordinal) { vm.switchHost(Host.entries[it]) }
        Text(vm.host.url,fontWeight = bold,color = C.primary)
        Note(if (vm.host == Host.Usb) "Connect your phone by USB, enable debugging and run adb reverse tcp:8000 tcp:8000 on the computer."
            else "The Android Studio emulator uses 10.0.2.2 to reach the computer’s localhost.")
        Note("Keep FastAPI running on 127.0.0.1:8000. Local HTTP is enabled in debug builds only.")
        HorizontalDivider(color = C.outlineVariant)
        StatusLine("Server", vm.health)
        StatusLine("Dataset", vm.readiness)
        vm.data?.metadata?.let {
            RowValue("Snapshot",it.snapshotId)
            RowValue("Data through",it.dataThrough.date())
        }
        (vm.catalog as? Load.Failed)?.let { Note(it.message,C.error) }
        Button(vm::refresh,Modifier.fillMaxWidth(),enabled = vm.catalog != Load.Loading) { Text("Reconnect and refresh") }
    }
    Inspector(vm)
}

@Composable
private fun StatusLine(name: String, status: Load<Status>) {
    when (status) {
        Load.Waiting -> RowValue(name,"Not checked")
        Load.Loading -> RowValue(name,"Checking…")
        is Load.Data -> RowValue(name,status.value.status,C.secondary)
        is Load.Failed -> RowValue(name,"Unavailable",C.error)
    }
}
