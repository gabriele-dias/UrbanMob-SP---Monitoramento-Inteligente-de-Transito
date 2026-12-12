import { StyleSheet, View } from "react-native";
import { Text } from "react-native-paper";

export const DEMO_NOTICE = "Dados demonstrativos, não representam o trânsito atual.";

export default function DemoNotice({ style }) {
  return (
    <View style={[styles.box, style]} accessibilityRole="text">
      <Text variant="labelMedium" style={styles.text}>
        {DEMO_NOTICE}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    backgroundColor: "#FFF4CC",
    borderColor: "#E6A700",
    borderRadius: 8,
    borderWidth: 1,
    marginBottom: 12,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  text: { color: "#5C4300" },
});
