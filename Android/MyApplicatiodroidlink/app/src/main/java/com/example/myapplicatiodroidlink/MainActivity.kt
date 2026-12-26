
package com.example.myapplicatiodroidlink

import android.os.Bundle
import android.content.Intent
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {

    private var requestConnect by mutableStateOf(false)
    private var status by mutableStateOf("DroidLink gotowy")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        handleRequest(intent)

        setContent {
            MaterialTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center
                ) {
                    Text(
                        "DroidLink",
                        style = MaterialTheme.typography.headlineLarge
                    )

                    Spacer(modifier = Modifier.height(30.dp))

                    if (requestConnect) {
                        Text("Komputer prosi o połączenie.")
                        Spacer(modifier = Modifier.height(8.dp))
                        Text("Czy zgadzasz się na udostępnienie ekranu?")

                        Spacer(modifier = Modifier.height(20.dp))

                        Button(
                            onClick = {
                                saveResponse("YES")
                                requestConnect = false
                                status = "Zgoda udzielona"
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("TAK — Połącz")
                        }

                        Spacer(modifier = Modifier.height(12.dp))

                        OutlinedButton(
                            onClick = {
                                saveResponse("NO")
                                requestConnect = false
                                status = "Połączenie odrzucone"
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("NIE — Odrzuć")
                        }
                    } else {
                        Text(status)
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleRequest(intent)
    }

    private fun handleRequest(intent: Intent?) {
        if (intent?.action ==
            "com.example.myapplicatiodroidlink.REQUEST_CONNECT"
        ) {
            requestConnect = true
            status = "Nowa prośba o połączenie"
        }
    }

    private fun saveResponse(response: String) {
        openFileOutput("response.txt", MODE_PRIVATE).use {
            it.write(response.toByteArray())
        }
    }
}
