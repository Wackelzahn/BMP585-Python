# BMP585 Python Library for Node-RED

This repository contains a Python library for interfacing with the BMP585 sensor, specifically optimized for use in Node-RED function nodes.

## Overview
The BMP585 is a high precision pressure sensor that can be easily integrated into your Node-RED flows. This README will guide you through the steps of using this library within Node-RED.

## Installation
To use this library in your Node-RED project, you need to have Node-RED and Python installed on your system. Follow these steps:

1. Install Node-RED:
   ```bash
   npm install -g node-red
   ```

2. Set up a virtual environment for Python:
   ```bash
   python -m venv bmp585-env
   source bmp585-env/bin/activate  # On Windows use `bmp585-env\Scripts\activate`
   ```

3. Install the required Python packages:
   ```bash
   pip install bmp585
   ```

## Usage in Node-RED
1. Open your Node-RED editor (usually at `http://localhost:1880`).
2. Drag a `function` node into your flow.
3. In the `function` node, you can use the following template to read sensor data:
   ```javascript
   const { BMP585 } = require('bmp585');
   
   const sensor = new BMP585();  
   
   sensor.read()
       .then(data => {
           msg.payload = data;
           node.send(msg);
       })
       .catch(err => {
           node.error(err);
       });
   ```
4. Connect the `function` node to a debug node or any other node that needs the sensor data.
5. Deploy your flow and monitor the output.

## Contributing
Feel free to fork this repository and submit pull requests for any improvements or fixes!

## License
This project is licensed under the MIT License. See the LICENSE file for details.