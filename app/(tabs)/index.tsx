import React, { useEffect, useState } from "react";
import { View, Text, StyleSheet, Image } from "react-native";
import * as Notifications from "expo-notifications";
import * as Device from "expo-device";

// Handle how notifications are displayed when the app is in the foreground.
// Must be set once, before registering listeners or requesting tokens.
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
    shouldShowBanner: true,
    shouldShowList: true,
  }),
});


export default function App() {
  // Set up push notification handler
  useEffect(() => {
    const configurePushNotifications = async () => {
      const { status: existingStatus } = await Notifications.getPermissionsAsync();
      let finalStatus = existingStatus;
      
      if (existingStatus !== 'granted') {
        const { status } = await Notifications.requestPermissionsAsync();
        finalStatus = status;
      }
      
      if (finalStatus !== 'granted') {
        console.log('Failed to get push token for push notification!');
        return;
      }

      try {
        const token = await Notifications.getExpoPushTokenAsync({
          projectId: "0544a8b3-822c-4cc4-927c-36002632bc6e"
        });
        console.log('Expo Push Token:', token.data);
        
        // Send this token to your backend
        try {
          await fetch('http://127.0.0.1:8000/register-device', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({ token: token.data }),
          });
        } catch (error) {
          console.log('Error sending token to backend:', error);
        }
      } catch (error) {
        console.log('Error getting push token:', error);
      }
    };

    configurePushNotifications();

    // Handle received notifications
    const notificationListener = Notifications.addNotificationReceivedListener(notification => {
      console.log('Notification received:', notification);
    });

    // Clean up listeners
    return () => {
      notificationListener.remove();
    };
  }, []);

  const [weather, setWeather] = useState({
    city: "Manila",
    temperature: 0,
    condition: "Clear",
    message: "It's a sunny day!",
    lastUpdate: new Date(),
  });

  // Import local icons (use relative paths so Metro/bundler resolves them reliably)
  const weatherIcons: Record<"Clear" | "Clouds" | "Rain" | "Thunderstorm", any> = {
    Clear: require("../../assets/images/sunny.png"),
    Clouds: require("../../assets/images/cloudy.png"),
    Rain: require("../../assets/images/rain.png"),
    Thunderstorm: require("../../assets/images/thunder.png"),
  };

  useEffect(() => {
    const fetchWeather = async () => {
      try {
        const res = await fetch(
          `https://api.openweathermap.org/data/2.5/weather?q=Manila&appid=5d9d4e05ec5c48b9c71efb980ca4632c&units=metric`
        );

        if (!res.ok) {
          const text = await res.text();
          console.error("Weather API error", res.status, text);
          return;
        }

        const data = await res.json();

        if (!data || !data.weather || !Array.isArray(data.weather) || !data.weather[0]) {
          console.error("Unexpected weather API response", data);
          return;
        }

        const condition = data.weather[0].main;
        let message = "";

        if (condition === "Clear") message = "It's a sunny day!";
        else if (condition === "Clouds") message = "Mild clouds today";
        else if (condition === "Rain") message = "Rain showers";
        else if (condition === "Thunderstorm") message = "Heavy rain and thunder";
        else message = "Weather update";

        setWeather({
          city: data.name || weather.city,
          temperature: data.main && typeof data.main.temp === "number" ? Math.round(data.main.temp) : weather.temperature,
          condition,
          message,
          lastUpdate: new Date(),
        });
      } catch (err) {
        console.error("Fetch error in fetchWeather", err);
      }
    };

    fetchWeather();
    const interval = setInterval(fetchWeather, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, []);

  return (
    <View style={styles.container}>
      {/* Header */}
      <Text style={styles.header}>Weather</Text>

      {/* City */}
      <Text style={styles.city}>{weather.city}</Text>

      {/* Icon */}
      <Image
        source={weatherIcons[weather.condition as keyof typeof weatherIcons] || weatherIcons["Clear"]}
        style={styles.icon}
      />

      {/* Temperature */}
      <Text style={styles.temp}>{weather.temperature}°C</Text>

      {/* Condition */}
      <Text style={styles.condition}>{weather.condition}</Text>

      {/* Message */}
      <Text style={styles.message}>{weather.message}</Text>

      {/* Last update */}
      <Text style={styles.update}>
        Last update:{" "}
        {weather.lastUpdate.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })}{" "}
        {weather.lastUpdate.toLocaleDateString()}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#EAF6FF",
    paddingTop: 50,
  },
  header: {
    fontSize: 32,
    fontWeight: "bold",
    marginBottom: 10,
  },
  city: {
    fontSize: 24,
    marginBottom: 10,
  },
  icon: {
    width: 100,
    height: 100,
    marginVertical: 10,
  },
  temp: {
    fontSize: 48,
    fontWeight: "bold",
  },
  condition: {
    fontSize: 22,
    marginTop: 5,
  },
  message: {
    fontSize: 18,
    marginVertical: 15,
    color: "#555",
  },
  update: {
    position: "absolute",
    bottom: 20,
    fontSize: 14,
    color: "#777",
  },
});


